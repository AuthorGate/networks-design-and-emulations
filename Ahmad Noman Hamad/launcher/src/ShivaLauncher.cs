// =============================================================================
//  START SHIVA - one-click graphical launcher for the SH!VA Network Automation Lab
//  Ahmad Noman Hamad - Network and Information Security
//  An-Najah National University - Supervisor: Dr. Jehad Hamamreh
//
//  * Windows Forms, .NET Framework 4.x, built with the csc.exe that ships with
//    Windows (see build.cmd). C# 5 syntax on purpose. No installation needed.
//  * Uses only the project's existing, authorized operations on the Ubuntu VM:
//    scripts/start.sh, scripts/stop.sh, scripts/status.sh,
//    web-dashboard/start.sh, web-dashboard/stop.sh, web-dashboard/status.sh,
//    and the dashboard's own authenticated REST API through an SSH tunnel.
//  * The dashboard access token is read over SSH into memory only. It is never
//    written to disk, never logged, never shown, and never sent to the page.
//    (Live Dashboard copies it to the clipboard for sign-in and clears it after
//    2 minutes.)
//  * A local bridge on 127.0.0.1 serves the interactive presentation and
//    forwards a fixed allowlist of lab operations to the dashboard backend.
// =============================================================================
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: System.Reflection.AssemblyTitle("START SHIVA")]
[assembly: System.Reflection.AssemblyProduct("SH!VA Network Automation Lab")]
[assembly: System.Reflection.AssemblyDescription("SH!VA - Netlab launcher (Ahmad Noman Hamad)")]
[assembly: System.Reflection.AssemblyVersion("1.0.0.0")]

namespace ShivaLauncher
{
    // ------------------------------------------------------------------ config
    class Cfg
    {
        public string Root, Internal, LogDir;
        public string User = "shiva";
        public List<string> Hosts = new List<string>();
        public string Key, KnownHosts, HostKeyAlias = "", ProjectDir = "~/Ahmad-Netlab-Project";
        public string Vmx = "", Vmrun = "", SshExe;
        public int RemotePort = 8088, LocalPort = 8088, BridgePort = 47811;
        public bool UseVmware = true;

        public string P(params string[] parts) { string p = Root; foreach (string s in parts) p = Path.Combine(p, s); return p; }

        public static Cfg Load()
        {
            Cfg c = new Cfg();
            c.Root = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            c.Internal = Path.Combine(c.Root, "launcher");
            c.LogDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "SHIVA-Netlab", "logs");
            string home = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            c.Key = Path.Combine(home, ".ssh", "shiva-lab");
            string ini = Path.Combine(c.Internal, "launcher.ini");
            if (File.Exists(ini))
            {
                foreach (string raw in File.ReadAllLines(ini))
                {
                    string line = raw.Trim();
                    if (line.Length == 0 || line.StartsWith("#") || line.StartsWith(";") || line.IndexOf('=') < 0) continue;
                    string k = line.Substring(0, line.IndexOf('=')).Trim().ToLowerInvariant();
                    string v = Environment.ExpandEnvironmentVariables(line.Substring(line.IndexOf('=') + 1).Trim());
                    int n;
                    switch (k)
                    {
                        case "sshuser": if (Regex.IsMatch(v, "^[a-z_][a-z0-9_-]{0,31}$")) c.User = v; break;
                        case "sshhosts": foreach (string h in v.Split(',')) { string t = h.Trim(); if (Regex.IsMatch(t, @"^[A-Za-z0-9.\-]+$")) c.Hosts.Add(t); } break;
                        case "hostkeyalias": if (Regex.IsMatch(v, @"^[A-Za-z0-9.\-]+$")) c.HostKeyAlias = v; break;
                        case "sshkey": if (v.Length > 0) c.Key = v; break;
                        case "projectdir": if (Regex.IsMatch(v, @"^~?/[A-Za-z0-9._/\-]+$")) c.ProjectDir = v; break;
                        case "vmxpath": c.Vmx = v; break;
                        case "vmrunpath": c.Vmrun = v; break;
                        case "dashboardport": if (int.TryParse(v, out n) && n > 1023 && n < 65536) c.RemotePort = n; break;
                        case "localdashboardport": if (int.TryParse(v, out n) && n > 1023 && n < 65536) c.LocalPort = n; break;
                        case "usevmware": c.UseVmware = !(v.Equals("no", StringComparison.OrdinalIgnoreCase) || v.Equals("false", StringComparison.OrdinalIgnoreCase) || v == "0"); break;
                        case "bridgeport": if (int.TryParse(v, out n) && n > 1023 && n < 65536) c.BridgePort = n; break;
                    }
                }
            }
            if (c.Hosts.Count == 0) c.Hosts.Add("192.168.244.132");
            c.KnownHosts = Path.Combine(home, ".ssh", "known_hosts");
            string sys = Environment.GetFolderPath(Environment.SpecialFolder.System);
            c.SshExe = Path.Combine(sys, "OpenSSH", "ssh.exe");
            if (!File.Exists(c.SshExe))
            {
                string alt = Path.Combine(Environment.GetEnvironmentVariable("WINDIR") ?? @"C:\Windows", @"Sysnative\OpenSSH\ssh.exe");
                if (File.Exists(alt)) c.SshExe = alt;
            }
            if (c.Vmrun.Length == 0 || !File.Exists(c.Vmrun))
            {
                foreach (string cand in new string[] { @"C:\Program Files (x86)\VMware\VMware Workstation\vmrun.exe", @"C:\Program Files\VMware\VMware Workstation\vmrun.exe" })
                    if (File.Exists(cand)) { c.Vmrun = cand; break; }
            }
            if (c.Vmx.Length == 0 || !File.Exists(c.Vmx)) c.Vmx = DetectVmx();
            if (!c.UseVmware) { c.Vmrun = ""; c.Vmx = ""; }
            return c;
        }

        // VMware Workstation inventory: pick a VM whose file is called Ubuntu*.vmx
        static string DetectVmx()
        {
            try
            {
                string inv = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "VMware", "inventory.vmls");
                if (!File.Exists(inv)) return "";
                foreach (Match m in Regex.Matches(File.ReadAllText(inv), "vmlist\\d+\\.config = \"([^\"]+\\.vmx)\""))
                {
                    string p = m.Groups[1].Value;
                    if (Path.GetFileName(p).StartsWith("Ubuntu", StringComparison.OrdinalIgnoreCase) && File.Exists(p)) return p;
                }
            }
            catch { }
            return "";
        }
    }

    // ------------------------------------------------------------------ log
    static class Log
    {
        static readonly object L = new object();
        public static string Dir;
        public static Func<string> SecretProvider;
        public static void W(string msg)
        {
            try
            {
                string s = msg ?? "";
                string sec = SecretProvider != null ? SecretProvider() : null;
                if (!string.IsNullOrEmpty(sec)) s = s.Replace(sec, "[REDACTED]");
                s = Regex.Replace(s, @"(?im)^.*access token.*$", "[line with token removed]");
                lock (L)
                {
                    Directory.CreateDirectory(Dir);
                    File.AppendAllText(Path.Combine(Dir, "launcher-" + DateTime.Now.ToString("yyyyMMdd") + ".log"),
                        DateTime.Now.ToString("HH:mm:ss ") + s + Environment.NewLine, Encoding.UTF8);
                }
            }
            catch { }
        }
    }

    // ------------------------------------------------------------------ lab state
    class LabStatus
    {
        public bool VmReachable, SshOk, DashboardRunning, VmPoweredOn, VmPowerKnown, KeyMissing, AuthFailed, ProjectMissing;
        public string Host = "", Lab = "", Detail = "";
        public DateTime When = DateTime.MinValue;
        public bool LabRunning { get { return Lab.StartsWith("RUNNING"); } }
    }

    class Lab
    {
        readonly Cfg c;
        public volatile LabStatus Last = new LabStatus();
        string token;                       // in memory only
        Process tunnel;
        public int TunnelPort;
        string lastGuestIp; DateTime guestIpAt = DateTime.MinValue;
        DateTime healthAt = DateTime.MinValue; bool healthOk;
        readonly object tlock = new object();

        public Lab(Cfg cfg) { c = cfg; Log.SecretProvider = delegate { return token; }; }
        public string TokenForClipboard { get { return token; } }
        public bool HasToken { get { return !string.IsNullOrEmpty(token); } }

        // Run a process without any console window.
        public int Run(string exe, string args, int timeoutMs, out string so, out string se)
        {
            StringBuilder o = new StringBuilder(), e = new StringBuilder();
            ProcessStartInfo psi = new ProcessStartInfo(exe, args);
            psi.UseShellExecute = false; psi.CreateNoWindow = true; psi.WindowStyle = ProcessWindowStyle.Hidden;
            psi.RedirectStandardOutput = true; psi.RedirectStandardError = true; psi.RedirectStandardInput = true;
            psi.StandardOutputEncoding = Encoding.UTF8; psi.StandardErrorEncoding = Encoding.UTF8;
            try
            {
                using (Process p = new Process())
                {
                    p.StartInfo = psi;
                    p.OutputDataReceived += delegate(object s, DataReceivedEventArgs a) { if (a.Data != null) lock (o) o.AppendLine(a.Data); };
                    p.ErrorDataReceived += delegate(object s, DataReceivedEventArgs a) { if (a.Data != null) lock (e) e.AppendLine(a.Data); };
                    p.Start(); p.StandardInput.Close();
                    p.BeginOutputReadLine(); p.BeginErrorReadLine();
                    if (!p.WaitForExit(timeoutMs)) { try { p.Kill(); } catch { } so = o.ToString(); se = e.ToString() + "\n(timed out)"; return -2; }
                    p.WaitForExit();
                    so = o.ToString(); se = e.ToString(); return p.ExitCode;
                }
            }
            catch (Exception ex) { so = ""; se = ex.Message; return -1; }
        }

        string SshBase(string host)
        {
            return "-i \"" + c.Key + "\" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=6 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 -o LogLevel=ERROR " + (c.HostKeyAlias.Length > 0 ? "-o StrictHostKeyChecking=yes -o HostKeyAlias=" + c.HostKeyAlias + " " : "") + c.User + "@" + host;
        }
        public int Ssh(string host, string cmd, int timeoutMs, out string so, out string se)
        {
            return Run(c.SshExe, SshBase(host) + " \"" + cmd.Replace("\"", "\\\"") + "\"", timeoutMs, out so, out se);
        }
        public int Ssh(string cmd, int timeoutMs, out string so, out string se)
        {
            string h = Last.Host;
            if (string.IsNullOrEmpty(h)) { so = ""; se = "Ubuntu VM not reachable"; return -3; }
            return Ssh(h, cmd, timeoutMs, out so, out se);
        }

        static bool TcpOpen(string host, int port, int ms)
        {
            try
            {
                using (TcpClient t = new TcpClient())
                {
                    IAsyncResult r = t.BeginConnect(host, port, null, null);
                    if (!r.AsyncWaitHandle.WaitOne(ms)) return false;
                    t.EndConnect(r); return true;
                }
            }
            catch { return false; }
        }

        public bool VmrunAvailable { get { return c.Vmrun.Length > 0 && File.Exists(c.Vmrun) && c.Vmx.Length > 0 && File.Exists(c.Vmx); } }

        public bool VmPoweredOn(out bool known)
        {
            known = false;
            if (!VmrunAvailable) return false;
            string so, se;
            int rc = Run(c.Vmrun, "-T ws list", 15000, out so, out se);
            if (rc != 0) return false;
            known = true;
            return so.IndexOf(c.Vmx, StringComparison.OrdinalIgnoreCase) >= 0;
        }

        string GuestIp()
        {
            if (!VmrunAvailable) return null;
            if (lastGuestIp != null && (DateTime.Now - guestIpAt).TotalSeconds < 60) return lastGuestIp;
            string so, se;
            int rc = Run(c.Vmrun, "-T ws getGuestIPAddress \"" + c.Vmx + "\"", 12000, out so, out se);
            string ip = so.Trim();
            guestIpAt = DateTime.Now;
            lastGuestIp = rc == 0 && Regex.IsMatch(ip, @"^\d{1,3}(\.\d{1,3}){3}$") ? ip : null;
            return lastGuestIp;
        }

        public string FindHost()
        {
            List<string> cand = new List<string>();
            if (!string.IsNullOrEmpty(Last.Host)) cand.Add(Last.Host);
            foreach (string h in c.Hosts) if (!cand.Contains(h)) cand.Add(h);
            foreach (string h in cand) if (TcpOpen(h, 22, 900)) return h;
            string g = GuestIp();
            if (g != null && !cand.Contains(g) && TcpOpen(g, 22, 1500)) return g;
            return null;
        }

        // One status probe: VM reachable? SSH ok? lab running? dashboard running?
        public LabStatus Probe()
        {
            LabStatus s = new LabStatus();
            s.When = DateTime.Now;
            if (!File.Exists(c.Key)) { s.KeyMissing = true; s.Detail = "SSH key not found: " + c.Key; Last = s; return s; }
            string host = FindHost();
            if (host == null)
            {
                bool known; s.VmPoweredOn = VmPoweredOn(out known); s.VmPowerKnown = known;
                s.Detail = known ? (s.VmPoweredOn ? "VM is on, network not reachable yet" : "Ubuntu VM is powered off") : "Ubuntu VM not reachable";
                Last = s; return s;
            }
            s.Host = host; s.VmReachable = true; s.VmPoweredOn = true; s.VmPowerKnown = true;
            string so, se;
            int rc = Ssh(host, "cd " + c.ProjectDir + " 2>/dev/null || { echo NOPROJECT; exit 0; }; echo \"LAB=$(./scripts/status.sh -q 2>/dev/null | head -n1)\"; if ./web-dashboard/status.sh >/dev/null 2>&1; then echo DASH=1; else echo DASH=0; fi", 20000, out so, out se);
            if (rc == 255 || rc < 0)
            {
                s.AuthFailed = se.IndexOf("denied", StringComparison.OrdinalIgnoreCase) >= 0 || se.IndexOf("Host key", StringComparison.OrdinalIgnoreCase) >= 0;
                s.Detail = "SSH failed: " + FirstLine(se);
                Last = s; return s;
            }
            s.SshOk = true;
            if (so.Contains("NOPROJECT")) { s.ProjectMissing = true; s.Detail = "Project folder not found on the VM"; Last = s; return s; }
            Match m = Regex.Match(so, @"LAB=(.*)");
            s.Lab = m.Success ? m.Groups[1].Value.Trim() : "UNKNOWN";
            if (s.Lab.Length == 0) s.Lab = "UNKNOWN";
            s.DashboardRunning = so.Contains("DASH=1");
            Last = s;
            return s;
        }

        static string FirstLine(string s)
        {
            if (string.IsNullOrEmpty(s)) return "";
            foreach (string l in s.Split('\n')) if (l.Trim().Length > 0) return l.Trim();
            return "";
        }
        public static string Tail(string s, int n)
        {
            string[] lines = (s ?? "").Replace("\r", "").Split('\n');
            List<string> keep = new List<string>();
            foreach (string l in lines) if (l.Trim().Length > 0 && l.IndexOf("token", StringComparison.OrdinalIgnoreCase) < 0) keep.Add(Regex.Replace(l, @"\x1b\[[0-9;]*m", ""));
            if (keep.Count > n) keep = keep.GetRange(keep.Count - n, n);
            return string.Join(Environment.NewLine, keep.ToArray());
        }

        public bool StartVm(out string err)
        {
            err = "";
            if (!VmrunAvailable) { err = "VMware vmrun or the Ubuntu .vmx file was not found."; return false; }
            string so, se;
            int rc = Run(c.Vmrun, "-T ws start \"" + c.Vmx + "\" gui", 180000, out so, out se);
            if (rc != 0) { err = FirstLine(se + so); return false; }
            return true;
        }

        public bool WaitForSsh(int seconds, Action<string> progress)
        {
            DateTime end = DateTime.Now.AddSeconds(seconds);
            while (DateTime.Now < end)
            {
                lastGuestIp = null;
                LabStatus s = Probe();
                if (s.SshOk) return true;
                int left = (int)(end - DateTime.Now).TotalSeconds;
                if (progress != null) progress("Waiting for the Ubuntu VM to boot... (" + Math.Max(0, left) + " s)");
                Thread.Sleep(4000);
            }
            return false;
        }

        // ---------------- project operations (existing scripts only) ----------------
        public bool StartLab(out string err)
        {
            string so, se;
            int rc = Ssh("cd " + c.ProjectDir + " && ./scripts/start.sh", 15 * 60 * 1000, out so, out se);
            Log.W("scripts/start.sh rc=" + rc + "\n" + Tail(so + "\n" + se, 40));
            err = rc == 0 ? "" : Tail(so + "\n" + se, 8);
            return rc == 0;
        }
        public bool StartDashboard(out string err)
        {
            string so, se;
            // start.sh prints the token: its output is filtered on the VM and never kept.
            int rc = Ssh("cd " + c.ProjectDir + " && out=$(./web-dashboard/start.sh 2>&1); rc=$?; printf '%s\\n' \"$out\" | grep -vi token | tail -n 8; exit $rc", 120000, out so, out se);
            Log.W("web-dashboard/start.sh rc=" + rc + "\n" + Tail(so + "\n" + se, 10));
            err = rc == 0 ? "" : Tail(so + "\n" + se, 6);
            return rc == 0;
        }
        public bool StopDashboard(out string err)
        {
            string so, se;
            int rc = Ssh("cd " + c.ProjectDir + " && ./web-dashboard/stop.sh", 120000, out so, out se);
            Log.W("web-dashboard/stop.sh rc=" + rc + "\n" + Tail(so + "\n" + se, 10));
            err = rc == 0 ? "" : Tail(so + "\n" + se, 6);
            return rc == 0;
        }
        public bool StopLab(out string err)
        {
            string so, se;
            int rc = Ssh("cd " + c.ProjectDir + " && ./scripts/stop.sh", 10 * 60 * 1000, out so, out se);
            Log.W("scripts/stop.sh rc=" + rc + "\n" + Tail(so + "\n" + se, 30));
            err = rc == 0 ? "" : Tail(so + "\n" + se, 8);
            return rc == 0;
        }
        public bool FetchToken(out string err)
        {
            string so, se;
            int rc = Ssh("cat ~/.local/state/shiva-netlab/web-dashboard/access-token", 15000, out so, out se);
            string t = (so ?? "").Trim();
            if (rc != 0 || !Regex.IsMatch(t, @"^[A-Za-z0-9_\-]{20,200}$")) { err = "could not read the dashboard access token"; return false; }
            token = t; err = ""; return true;
        }

        // ---------------- SSH tunnel to the dashboard ----------------
        static bool PortFree(int port)
        {
            try { TcpListener l = new TcpListener(IPAddress.Loopback, port); l.Start(); l.Stop(); return true; } catch { return false; }
        }
        public bool TunnelAlive { get { lock (tlock) return TunnelPort > 0 && (tunnel == null || !tunnel.HasExited); } }

        public bool EnsureTunnel(out string err)
        {
            err = "";
            lock (tlock)
            {
                if (TunnelPort > 0 && (tunnel == null || !tunnel.HasExited) && HealthRaw(TunnelPort, 2500)) return true;
                CloseTunnelLocked();
                // reuse a tunnel the user already opened (e.g. the documented manual command)
                foreach (int p in new int[] { c.LocalPort, 18088 })
                    if (!PortFree(p) && HealthRaw(p, 2000)) { TunnelPort = p; tunnel = null; Log.W("reusing existing tunnel on port " + p); return true; }
                int port = PortFree(c.LocalPort) ? c.LocalPort : (PortFree(18088) ? 18088 : 0);
                if (port == 0) { err = "local ports " + c.LocalPort + " and 18088 are both busy"; return false; }
                string host = Last.Host;
                if (string.IsNullOrEmpty(host)) { err = "Ubuntu VM not reachable"; return false; }
                ProcessStartInfo psi = new ProcessStartInfo(c.SshExe, "-N -o ExitOnForwardFailure=yes -L " + port + ":127.0.0.1:" + c.RemotePort + " " + SshBase(host));
                psi.UseShellExecute = false; psi.CreateNoWindow = true; psi.WindowStyle = ProcessWindowStyle.Hidden;
                psi.RedirectStandardError = true; psi.RedirectStandardOutput = true; psi.RedirectStandardInput = true;
                try { tunnel = Process.Start(psi); tunnel.StandardInput.Close(); tunnel.BeginErrorReadLine(); tunnel.BeginOutputReadLine(); }
                catch (Exception ex) { err = ex.Message; return false; }
                for (int i = 0; i < 40; i++)
                {
                    if (tunnel.HasExited) { err = "SSH tunnel closed (exit " + tunnel.ExitCode + ")"; tunnel = null; return false; }
                    if (HealthRaw(port, 800)) { TunnelPort = port; Log.W("tunnel up on 127.0.0.1:" + port); return true; }
                    Thread.Sleep(300);
                }
                err = "the dashboard did not answer through the SSH tunnel";
                CloseTunnelLocked();
                return false;
            }
        }
        void CloseTunnelLocked()
        {
            if (tunnel != null) { try { if (!tunnel.HasExited) tunnel.Kill(); } catch { } tunnel = null; }
            TunnelPort = 0;
        }
        public void CloseTunnel() { lock (tlock) CloseTunnelLocked(); }
        public void Forget() { token = null; healthOk = false; }

        static bool HealthRaw(int port, int ms)
        {
            try
            {
                HttpWebRequest r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port + "/api/health");
                r.Proxy = null; r.Timeout = ms; r.ReadWriteTimeout = ms;
                using (HttpWebResponse resp = (HttpWebResponse)r.GetResponse())
                using (StreamReader sr = new StreamReader(resp.GetResponseStream()))
                    return sr.ReadToEnd().Contains("shiva-web-dashboard");
            }
            catch { return false; }
        }
        public bool LiveReady()
        {
            if (!HasToken || TunnelPort == 0) return false;
            if ((DateTime.Now - healthAt).TotalSeconds > 3) { healthOk = TunnelAlive && HealthRaw(TunnelPort, 1500); healthAt = DateTime.Now; }
            return healthOk;
        }

        // Authenticated call to the dashboard backend (token added here, never in the page).
        public string Backend(string method, string path, string body, int timeoutMs, out int status)
        {
            status = 0;
            try
            {
                HttpWebRequest r = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + TunnelPort + path);
                r.Method = method; r.Proxy = null; r.Timeout = timeoutMs; r.ReadWriteTimeout = timeoutMs;
                r.Headers["Authorization"] = "Bearer " + token;
                r.Accept = "application/json";
                if (body != null)
                {
                    byte[] b = Encoding.UTF8.GetBytes(body);
                    r.ContentType = "application/json"; r.ContentLength = b.Length;
                    using (Stream s = r.GetRequestStream()) s.Write(b, 0, b.Length);
                }
                using (HttpWebResponse resp = (HttpWebResponse)r.GetResponse())
                using (StreamReader sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8))
                { status = (int)resp.StatusCode; return sr.ReadToEnd(); }
            }
            catch (WebException we)
            {
                HttpWebResponse resp = we.Response as HttpWebResponse;
                if (resp != null)
                {
                    status = (int)resp.StatusCode;
                    using (StreamReader sr = new StreamReader(resp.GetResponseStream(), Encoding.UTF8)) return sr.ReadToEnd();
                }
                status = 502; return "{\"detail\":\"live lab not reachable\"}";
            }
            catch (Exception) { status = 502; return "{\"detail\":\"live lab not reachable\"}"; }
        }
    }

    // ------------------------------------------------------------------ local bridge
    // Serves the presentation and a fixed allowlist of lab operations on 127.0.0.1 only.
    class Bridge
    {
        readonly Lab lab; readonly string html; TcpListener listener;
        public int Port;
        public Func<string> StatusMessage;
        public Bridge(Lab l, string htmlPath) { lab = l; html = htmlPath; }

        public bool Start(int preferred)
        {
            for (int p = preferred; p < preferred + 6; p++)
            {
                try { listener = new TcpListener(IPAddress.Loopback, p); listener.Start(); Port = p; break; }
                catch { listener = null; }
            }
            if (listener == null) return false;
            Thread t = new Thread(Loop); t.IsBackground = true; t.Start();
            Log.W("bridge listening on 127.0.0.1:" + Port);
            return true;
        }
        public void Stop() { try { if (listener != null) listener.Stop(); } catch { } }

        void Loop()
        {
            while (true)
            {
                TcpClient cl;
                try { cl = listener.AcceptTcpClient(); } catch { return; }
                ThreadPool.QueueUserWorkItem(delegate { try { Handle(cl); } catch { } finally { try { cl.Close(); } catch { } } });
            }
        }

        static string Esc(string s)
        {
            StringBuilder b = new StringBuilder();
            foreach (char ch in s ?? "")
            {
                if (ch == '"' || ch == '\\') b.Append('\\').Append(ch);
                else if (ch < 32) b.Append("\\u").Append(((int)ch).ToString("x4"));
                else b.Append(ch);
            }
            return b.ToString();
        }

        void Handle(TcpClient cl)
        {
            cl.ReceiveTimeout = 5000; cl.SendTimeout = 15000;
            NetworkStream ns = cl.GetStream();
            // read headers (max 16 KB)
            MemoryStream ms = new MemoryStream(); byte[] buf = new byte[4096]; int headerEnd = -1;
            while (headerEnd < 0 && ms.Length < 16384)
            {
                int n = ns.Read(buf, 0, buf.Length); if (n <= 0) return;
                ms.Write(buf, 0, n);
                string sofar = Encoding.ASCII.GetString(ms.ToArray());
                headerEnd = sofar.IndexOf("\r\n\r\n", StringComparison.Ordinal);
            }
            if (headerEnd < 0) return;
            string head = Encoding.ASCII.GetString(ms.ToArray(), 0, headerEnd);
            string[] lines = head.Split(new string[] { "\r\n" }, StringSplitOptions.None);
            string[] rl = lines[0].Split(' ');
            if (rl.Length < 3) return;
            string method = rl[0], target = rl[1];
            Dictionary<string, string> h = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            for (int i = 1; i < lines.Length; i++) { int k = lines[i].IndexOf(':'); if (k > 0) h[lines[i].Substring(0, k).Trim()] = lines[i].Substring(k + 1).Trim(); }

            // DNS-rebinding / cross-site protection
            string host; h.TryGetValue("Host", out host);
            if (host != "127.0.0.1:" + Port && host != "localhost:" + Port) { Send(ns, 403, "application/json", "{\"detail\":\"forbidden host\"}"); return; }
            string origin; h.TryGetValue("Origin", out origin);
            if (origin != null && origin != "http://127.0.0.1:" + Port && origin != "http://localhost:" + Port) { Send(ns, 403, "application/json", "{\"detail\":\"forbidden origin\"}"); return; }

            string path = target, query = "";
            int q = target.IndexOf('?'); if (q >= 0) { path = target.Substring(0, q); query = target.Substring(q + 1); }

            if (method == "GET" && (path == "/" || path == "/index.html"))
            {
                if (!File.Exists(html)) { Send(ns, 404, "text/plain", "presentation file missing"); return; }
                SendBytes(ns, 200, "text/html; charset=utf-8", File.ReadAllBytes(html)); return;
            }
            if (method == "GET" && path == "/favicon.ico") { Send(ns, 204, "text/plain", ""); return; }
            if (method == "GET" && path == "/bridge/status")
            {
                LabStatus s = lab.Last; bool ready = lab.LiveReady();
                string msg = ready ? "connected" : (StatusMessage != null ? StatusMessage() : "not connected");
                Send(ns, 200, "application/json", "{\"bridge\":true,\"vm\":" + (s.VmReachable ? "true" : "false") + ",\"lab\":\"" + Esc(s.Lab) + "\",\"dashboard\":" + (s.DashboardRunning ? "true" : "false") + ",\"ready\":" + (ready ? "true" : "false") + ",\"message\":\"" + Esc(msg) + "\"}");
                return;
            }
            if (path.StartsWith("/bridge/"))
            {
                if (!lab.LiveReady()) { Send(ns, 503, "application/json", "{\"detail\":\"live lab not connected\"}"); return; }
                int st;
                if (method == "GET" && path == "/bridge/live")
                {
                    int s1, s2;
                    string state = lab.Backend("GET", "/api/state", null, 5000, out s1);
                    string ops = lab.Backend("GET", "/api/ops", null, 5000, out s2);
                    if (s1 != 200 || s2 != 200) { Send(ns, 502, "application/json", "{\"detail\":\"backend error\"}"); return; }
                    Send(ns, 200, "application/json", "{\"state\":" + state + ",\"ops\":" + ops + "}");
                    return;
                }
                if (method != "POST") { Send(ns, 405, "application/json", "{\"detail\":\"method not allowed\"}"); return; }
                string xb; h.TryGetValue("X-SHIVA-Bridge", out xb);
                if (xb != "1") { Send(ns, 403, "application/json", "{\"detail\":\"missing bridge header\"}"); return; }
                string api = null, body = "{}";
                switch (path)
                {
                    case "/bridge/ping/start": api = "/api/ping/start"; body = "{\"interval_ms\":100,\"duration_s\":900}"; break;
                    case "/bridge/ping/stop": api = "/api/ping/stop"; break;
                    case "/bridge/link/restore": api = "/api/link/restore"; break;
                    case "/bridge/reset": api = "/api/reset"; break;
                    case "/bridge/link/cut":
                        string mode = query == "mode=silent" ? "silent" : query == "mode=link" ? "link" : null;
                        if (mode == null) { Send(ns, 400, "application/json", "{\"detail\":\"mode must be link or silent\"}"); return; }
                        api = "/api/link/cut"; body = "{\"mode\":\"" + mode + "\"}"; break;
                }
                if (api == null) { Send(ns, 404, "application/json", "{\"detail\":\"not found\"}"); return; }
                Log.W("bridge op " + path + (query.Length > 0 ? "?" + query : ""));
                string res = lab.Backend("POST", api, body, 120000, out st);
                Log.W("bridge op " + path + " -> " + st);
                Send(ns, st == 0 ? 502 : st, "application/json", res);
                return;
            }
            Send(ns, 404, "text/plain", "not found");
        }

        static void Send(NetworkStream ns, int code, string type, string body) { SendBytes(ns, code, type, Encoding.UTF8.GetBytes(body ?? "")); }
        static void SendBytes(NetworkStream ns, int code, string type, byte[] body)
        {
            string reason = code == 200 ? "OK" : code == 204 ? "No Content" : code == 403 ? "Forbidden" : code == 404 ? "Not Found" : code == 503 ? "Service Unavailable" : "Status";
            string hdr = "HTTP/1.1 " + code + " " + reason + "\r\nContent-Type: " + type + "\r\nContent-Length: " + body.Length +
                "\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\nX-Frame-Options: DENY\r\nConnection: close\r\n\r\n";
            byte[] hb = Encoding.ASCII.GetBytes(hdr);
            ns.Write(hb, 0, hb.Length); ns.Write(body, 0, body.Length); ns.Flush();
        }
    }

    // ------------------------------------------------------------------ UI
    static class Theme
    {
        public static readonly Color Bg = Color.FromArgb(6, 9, 17), Panel = Color.FromArgb(13, 19, 34), PanelHi = Color.FromArgb(19, 28, 50),
            Line = Color.FromArgb(32, 44, 68), Text = Color.FromArgb(232, 238, 248), Muted = Color.FromArgb(141, 153, 176), Faint = Color.FromArgb(86, 98, 122),
            Cyan = Color.FromArgb(34, 211, 238), Purple = Color.FromArgb(167, 139, 250), Red = Color.FromArgb(251, 113, 133), Green = Color.FromArgb(52, 211, 153), Amber = Color.FromArgb(251, 191, 36);
        public static GraphicsPath Round(RectangleF r, float rad)
        {
            GraphicsPath p = new GraphicsPath(); float d = rad * 2;
            p.AddArc(r.X, r.Y, d, d, 180, 90); p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
            p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90); p.AddArc(r.X, r.Bottom - d, d, d, 90, 90); p.CloseFigure(); return p;
        }
    }

    class Tile : Button
    {
        public string Title, Caption, Glyph; public Color Accent = Theme.Cyan;
        bool hover, down;
        public Tile(string title, string caption, string glyph, Color accent)
        {
            Title = title; Caption = caption; Glyph = glyph; Accent = accent;
            Text = title; AccessibleName = title; AccessibleDescription = caption; AccessibleRole = AccessibleRole.PushButton;
            FlatStyle = FlatStyle.Flat; FlatAppearance.BorderSize = 0; BackColor = Theme.Bg; Cursor = Cursors.Hand;
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
        }
        protected override void OnMouseEnter(EventArgs e) { hover = true; Invalidate(); base.OnMouseEnter(e); }
        protected override void OnMouseLeave(EventArgs e) { hover = false; down = false; Invalidate(); base.OnMouseLeave(e); }
        protected override void OnMouseDown(MouseEventArgs e) { down = true; Invalidate(); base.OnMouseDown(e); }
        protected override void OnMouseUp(MouseEventArgs e) { down = false; Invalidate(); base.OnMouseUp(e); }
        protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }
        protected override void OnPaint(PaintEventArgs pe)
        {
            Graphics g = pe.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
            g.Clear(Theme.Bg);
            RectangleF r = new RectangleF(1.5f, 1.5f + (down ? 1 : 0), Width - 3, Height - 3);
            bool en = Enabled;
            using (GraphicsPath p = Theme.Round(r, 14))
            {
                using (LinearGradientBrush b = new LinearGradientBrush(r, hover && en ? Theme.PanelHi : Theme.Panel, Theme.Bg, 90f)) g.FillPath(b, p);
                Color border = !en ? Theme.Line : (hover || Focused) ? Accent : Color.FromArgb(70, Accent);
                using (Pen pen = new Pen(border, hover && en ? 1.8f : 1.2f)) g.DrawPath(pen, p);
            }
            Color fg = en ? Theme.Text : Theme.Faint, ac = en ? Accent : Theme.Faint;
            using (Font gf = new Font("Segoe MDL2 Assets", 20f))
            using (Brush gb = new SolidBrush(ac)) g.DrawString(Glyph, gf, gb, 18, 18);
            using (Font tf = new Font("Segoe UI Semibold", 11.5f))
            using (Brush tb = new SolidBrush(fg)) g.DrawString(Title, tf, tb, 16, Height - 56);
            using (Font cf = new Font("Segoe UI", 9f))
            using (Brush cb = new SolidBrush(en ? Theme.Muted : Theme.Faint))
                g.DrawString(Caption, cf, cb, new RectangleF(17, Height - 31, Width - 24, 22));
        }
    }

    class MainForm : Form
    {
        readonly Cfg c; readonly Lab lab; readonly Bridge bridge;
        Tile tStart, tDash, tPres, tPaper, tPpt, tDocs, tFiles, tStop;
        Label pill, footer;
        Color pillColor = Theme.Muted;
        string pillText = "Checking the Ubuntu lab...";
        volatile bool busy, probing;
        System.Windows.Forms.Timer poll, clipTimer, dots;
        Image logo;
        int dotN;
        string busyText;

        [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int attr, ref int val, int size);

        public MainForm(Cfg cfg, Lab l, Bridge b)
        {
            c = cfg; lab = l; bridge = b;
            Text = "START SHIVA - SH!VA Network Automation Lab";
            ClientSize = new Size(920, 560); FormBorderStyle = FormBorderStyle.FixedSingle; MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen; BackColor = Theme.Bg; ForeColor = Theme.Text; Font = new Font("Segoe UI", 9.5f);
            DoubleBuffered = true;
            try { Icon = new Icon(Path.Combine(c.Internal, "assets", "shiva.ico")); } catch { }
            try { logo = Image.FromFile(Path.Combine(c.Internal, "assets", "shiva-128.png")); } catch { }

            pill = new Label(); pill.AutoSize = false; pill.Location = new Point(40, 150); pill.Size = new Size(840, 30); pill.BackColor = Color.Transparent;
            pill.Paint += PaintPill; Controls.Add(pill);

            int x0 = 40, y0 = 200, w = 201, hh = 128, gap = 12;
            tStart = AddTile("Start Project", "VM, lab and dashboard", "\uE768", Theme.Cyan, x0, y0);
            tDash = AddTile("Live Dashboard", "The real lab, in the browser", "\uE9D9", Theme.Cyan, x0 + (w + gap), y0);
            tPres = AddTile("Interactive Presentation", "Animated, works offline", "\uE7F4", Theme.Purple, x0 + 2 * (w + gap), y0);
            tPaper = AddTile("Research Paper", "Final paper (PDF)", "\uE8A5", Theme.Purple, x0 + 3 * (w + gap), y0);
            tPpt = AddTile("PowerPoint Presentation", "12 slides (PPTX)", "\uE7C3", Theme.Purple, x0, y0 + hh + gap);
            tDocs = AddTile("Documentation", "Setup and reproduction guide", "\uE8BD", Theme.Purple, x0 + (w + gap), y0 + hh + gap);
            tFiles = AddTile("Project Files", "Open this folder", "\uE8B7", Theme.Cyan, x0 + 2 * (w + gap), y0 + hh + gap);
            tStop = AddTile("Stop Project", "Dashboard and lab", "\uE71A", Theme.Red, x0 + 3 * (w + gap), y0 + hh + gap);
            foreach (Tile t in new Tile[] { tStart, tDash, tPres, tPaper, tPpt, tDocs, tFiles, tStop }) t.Size = new Size(w, hh);

            footer = new Label(); footer.AutoSize = false; footer.Location = new Point(40, 492); footer.Size = new Size(840, 44);
            footer.ForeColor = Theme.Muted; footer.BackColor = Color.Transparent; footer.Font = new Font("Segoe UI", 9.5f); footer.Text = "Ready. Documents and the presentation always work, even when the Ubuntu VM is off.";
            Controls.Add(footer);

            tStart.Click += delegate { StartProject(null); };
            tDash.Click += delegate { LiveDashboard(); };
            tPres.Click += delegate { Presentation(); };
            tPaper.Click += delegate { OpenDoc(c.P("paper", "SHIVA-Final-Report.pdf"), null); };
            tPpt.Click += delegate { OpenDoc(c.P("presentation", "SHIVA-Presentation.pptx"), c.P("presentation", "SHIVA-Presentation.pdf")); };
            tDocs.Click += delegate { OpenDoc(c.P("docs", "Reproduction-Guide.pdf"), null); };
            tFiles.Click += delegate { Shell("explorer.exe", "\"" + c.Root + "\""); footer.Text = "Opened the project folder in File Explorer."; };
            tStop.Click += delegate { StopProject(); };

            poll = new System.Windows.Forms.Timer(); poll.Interval = 8000; poll.Tick += delegate { ProbeAsync(); }; poll.Start();
            dots = new System.Windows.Forms.Timer(); dots.Interval = 450; dots.Tick += delegate { if (busy && busyText != null) { dotN = (dotN + 1) % 4; footer.Text = busyText + new string('.', dotN); } };
            dots.Start();
            bridge.StatusMessage = delegate { return BridgeMessage(); };
            Shown += delegate { ProbeAsync(); };
            FormClosing += delegate { try { lab.CloseTunnel(); lab.Forget(); bridge.Stop(); } catch { } };
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            try { int on = 1; DwmSetWindowAttribute(Handle, 20, ref on, 4); } catch { }
        }

        Tile AddTile(string t, string cap, string glyph, Color ac, int x, int y)
        {
            Tile tile = new Tile(t, cap, glyph, ac); tile.Location = new Point(x, y); Controls.Add(tile); return tile;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.AntiAlias;
            using (GraphicsPath gp = new GraphicsPath())
            {
                gp.AddEllipse(600, -250, 520, 390);
                using (PathGradientBrush pb = new PathGradientBrush(gp)) { pb.CenterColor = Color.FromArgb(46, Theme.Purple); pb.SurroundColors = new Color[] { Color.FromArgb(0, Theme.Purple) }; g.FillPath(pb, gp); }
            }
            using (GraphicsPath gp = new GraphicsPath())
            {
                gp.AddEllipse(-160, -170, 420, 300);
                using (PathGradientBrush pb = new PathGradientBrush(gp)) { pb.CenterColor = Color.FromArgb(26, Theme.Cyan); pb.SurroundColors = new Color[] { Color.FromArgb(0, Theme.Cyan) }; g.FillPath(pb, gp); }
            }
            if (logo != null)
            {
                using (GraphicsPath lp = Theme.Round(new RectangleF(40, 36, 84, 84), 18)) { g.SetClip(lp); g.DrawImage(logo, 40, 36, 84, 84); g.ResetClip(); }
            }
            using (Font big = new Font("Segoe UI", 40f, FontStyle.Bold))
            {
                float x = 142, y = 28;
                using (Brush w = new SolidBrush(Theme.Text))
                {
                    g.DrawString("SH", big, w, x, y);
                    float sh = g.MeasureString("SH", big, PointF.Empty, StringFormat.GenericTypographic).Width;
                    RectangleF br = new RectangleF(x + sh + 2, y, 30, 70);
                    using (LinearGradientBrush lg = new LinearGradientBrush(br, Theme.Cyan, Theme.Purple, 90f)) g.DrawString("!", big, lg, x + sh - 2, y);
                    float bw = g.MeasureString("!", big, PointF.Empty, StringFormat.GenericTypographic).Width;
                    g.DrawString("VA", big, w, x + sh + bw + 6, y);
                }
            }
            using (Font sub = new Font("Segoe UI Light", 15f)) using (Brush b = new SolidBrush(Color.FromArgb(214, 224, 238))) g.DrawString("Network Automation Lab", sub, b, 146, 92);
            using (Font f = new Font("Segoe UI", 9f)) using (Brush b = new SolidBrush(Theme.Muted))
            {
                StringFormat sf = new StringFormat(); sf.Alignment = StringAlignment.Far;
                g.DrawString("Ahmad Noman Hamad\nNetwork and Information Security\nAn-Najah National University\nSupervisor: Dr. Jehad Hamamreh", f, b, new RectangleF(560, 46, 320, 80), sf);
            }
        }

        void PaintPill(object s, PaintEventArgs e)
        {
            Graphics g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
            using (Font f = new Font("Segoe UI Semibold", 10f))
            {
                SizeF sz = g.MeasureString(pillText, f);
                RectangleF r = new RectangleF(0.5f, 1.5f, sz.Width + 44, 26);
                using (GraphicsPath p = Theme.Round(r, 13))
                {
                    using (Brush b = new SolidBrush(Color.FromArgb(22, pillColor))) g.FillPath(b, p);
                    using (Pen pen = new Pen(Color.FromArgb(110, pillColor))) g.DrawPath(pen, p);
                }
                using (Brush b = new SolidBrush(pillColor)) { g.FillEllipse(b, 14, 10.5f, 8, 8); g.DrawString(pillText, f, b, 30, 5); }
            }
        }

        void SetPill(string text, Color col) { pillText = text; pillColor = col; pill.Invalidate(); }
        void UI(Action a) { if (IsDisposed) return; if (InvokeRequired) { try { BeginInvoke(a); } catch { } } else a(); }

        string BridgeMessage()
        {
            LabStatus s = lab.Last;
            if (!s.VmReachable) return "Ubuntu VM offline";
            if (!s.LabRunning) return "lab is stopped (use Start Project)";
            if (!s.DashboardRunning) return "dashboard backend not running";
            return "connecting...";
        }

        void ApplyStatus(LabStatus s)
        {
            if (s.KeyMissing) SetPill("SSH key missing - documents and offline presentation still work", Theme.Amber);
            else if (!s.VmReachable) SetPill(s.VmPowerKnown && !s.VmPoweredOn ? "Ubuntu VM is powered off" : "Ubuntu lab offline", Theme.Muted);
            else if (!s.SshOk) SetPill("Ubuntu VM online - SSH sign-in failed", Theme.Amber);
            else if (s.ProjectMissing) SetPill("Ubuntu VM online - project folder not found", Theme.Amber);
            else if (s.LabRunning) SetPill("Ubuntu lab online  ·  Lab " + s.Lab + "  ·  Dashboard " + (s.DashboardRunning ? "running" : "stopped") + (lab.LiveReady() ? "  ·  Live link ready" : ""), Theme.Green);
            else SetPill("Ubuntu VM online  ·  Lab " + s.Lab.ToLowerInvariant() + "  ·  Dashboard " + (s.DashboardRunning ? "running" : "stopped"), Theme.Cyan);
        }

        void ProbeAsync()
        {
            if (probing || busy) return;
            probing = true;
            Task.Factory.StartNew(delegate
            {
                LabStatus s = null;
                try { s = lab.Probe(); } catch (Exception ex) { Log.W("probe error " + ex.Message); }
                probing = false;
                if (s != null) UI(delegate { ApplyStatus(s); });
            });
        }

        void Busy(bool on, string text)
        {
            busy = on; busyText = on ? text : null;
            foreach (Tile t in new Tile[] { tStart, tDash, tStop }) t.Enabled = !on;
            UseWaitCursor = false;
            if (!on && text != null) footer.Text = text;
            if (on) footer.Text = text;
        }
        void Progress(string text) { UI(delegate { busyText = text; footer.Text = text; }); }

        static void Shell(string file, string args)
        {
            try { ProcessStartInfo p = new ProcessStartInfo(file, args); p.UseShellExecute = true; Process.Start(p); }
            catch (Exception ex) { MessageBox.Show("Could not open:\n" + file + "\n\n" + ex.Message, "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Warning); }
        }
        void OpenDoc(string main, string fallback)
        {
            string f = File.Exists(main) ? main : (fallback != null && File.Exists(fallback) ? fallback : null);
            if (f == null) { MessageBox.Show(this, "The file is missing from the project folder:\n" + main, "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
            try { ProcessStartInfo p = new ProcessStartInfo(f); p.UseShellExecute = true; Process.Start(p); footer.Text = "Opened " + Path.GetFileName(f); }
            catch (Exception)
            {
                if (fallback != null && File.Exists(fallback) && f != fallback)
                {
                    try { ProcessStartInfo p = new ProcessStartInfo(fallback); p.UseShellExecute = true; Process.Start(p); footer.Text = "No app for " + Path.GetExtension(f) + " - opened " + Path.GetFileName(fallback); return; } catch { }
                }
                MessageBox.Show(this, "Windows has no program to open:\n" + f, "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        // ------------------------------------------------ Start Project
        // Returns true when the lab, dashboard, tunnel and token are ready.
        bool StartSequence(out string fail)
        {
            fail = null;
            Progress("Checking the Ubuntu VM");
            LabStatus s = lab.Probe();
            if (s.KeyMissing) { fail = "The SSH key was not found:\n" + c.Key + "\n\nThe live lab needs the authorized SSH key on this computer. Documents and the offline presentation still work."; return false; }
            if (!s.VmReachable)
            {
                if (lab.VmrunAvailable && !(s.VmPowerKnown && s.VmPoweredOn))
                {
                    Progress("Starting the Ubuntu virtual machine (VMware)");
                    string err;
                    if (!lab.StartVm(out err)) { fail = "VMware could not start the Ubuntu VM automatically:\n" + err + "\n\n" + ManualVm(); return false; }
                }
                else if (!lab.VmrunAvailable) { fail = "The Ubuntu VM is not reachable and VMware automation is not available on this computer.\n\n" + ManualVm(); return false; }
                if (!lab.WaitForSsh(240, Progress)) { fail = "The Ubuntu VM did not answer on the network within 4 minutes.\n\n" + ManualVm(); return false; }
                s = lab.Last;
            }
            if (!s.SshOk) { fail = "The VM is on, but SSH sign-in failed:\n" + s.Detail + "\n\nCheck that the key " + c.Key + " is still authorized on the VM."; return false; }
            if (s.ProjectMissing) { fail = "The project folder " + c.ProjectDir + " was not found on the VM."; return false; }
            string e2;
            if (!s.LabRunning)
            {
                Progress("Starting the network lab (netlab + containerlab). This can take 1-3 minutes");
                if (!lab.StartLab(out e2)) { fail = "scripts/start.sh reported a problem:\n\n" + e2; return false; }
            }
            Progress("Starting the web dashboard backend");
            if (!lab.StartDashboard(out e2)) { fail = "web-dashboard/start.sh reported a problem:\n\n" + e2; return false; }
            Progress("Opening a secure SSH tunnel to the dashboard");
            if (!lab.EnsureTunnel(out e2)) { fail = "Could not open the SSH tunnel:\n" + e2; return false; }
            if (!lab.FetchToken(out e2)) { fail = "The dashboard is running but " + e2 + "."; return false; }
            lab.Probe();
            return true;
        }
        static string ManualVm()
        {
            return "Please do this once by hand:\n  1. Open VMware Workstation.\n  2. Start the \"Ubuntu\" virtual machine and wait until it has booted.\n  3. Click Start Project again.";
        }

        void StartProject(Action after)
        {
            if (busy) return;
            Busy(true, "Starting the project");
            Task.Factory.StartNew(delegate
            {
                string fail = null; bool ok = false;
                try { ok = StartSequence(out fail); } catch (Exception ex) { fail = ex.Message; Log.W("start error " + ex); }
                UI(delegate
                {
                    Busy(false, ok ? "Project running: lab, dashboard and live link are ready." : "Start Project did not finish. Documents and the offline presentation still work.");
                    ApplyStatus(lab.Last);
                    if (!ok) MessageBox.Show(this, fail, "START SHIVA - Start Project", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    else if (after != null) after();
                });
            });
        }

        // ------------------------------------------------ Live Dashboard
        void LiveDashboard()
        {
            if (busy) return;
            LabStatus s = lab.Last;
            bool ready = s.LabRunning && s.DashboardRunning && lab.HasToken && lab.TunnelAlive;
            if (ready) { OpenDashboard(); return; }
            if (s.LabRunning && s.DashboardRunning)
            {
                Busy(true, "Connecting to the dashboard");
                Task.Factory.StartNew(delegate
                {
                    string e1, e2; bool ok = lab.EnsureTunnel(out e1) && lab.FetchToken(out e2);
                    UI(delegate { Busy(false, ok ? "Dashboard connected." : "Could not connect to the dashboard."); if (ok) OpenDashboard(); else MessageBox.Show(this, "Could not connect to the dashboard:\n" + e1, "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Information); });
                });
                return;
            }
            DialogResult r = MessageBox.Show(this, "The live lab is not running yet.\n\nStart the project now? (Ubuntu VM, network lab and dashboard)", "START SHIVA - Live Dashboard", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
            if (r == DialogResult.Yes) StartProject(OpenDashboard);
        }
        void OpenDashboard()
        {
            string tok = lab.TokenForClipboard;
            if (string.IsNullOrEmpty(tok) || lab.TunnelPort == 0) { MessageBox.Show(this, "The dashboard is not connected yet. Click Start Project first.", "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
            try { Clipboard.SetText(tok); } catch { }
            if (clipTimer != null) clipTimer.Stop();
            clipTimer = new System.Windows.Forms.Timer(); clipTimer.Interval = 120000;
            clipTimer.Tick += delegate { clipTimer.Stop(); try { if (Clipboard.ContainsText() && Clipboard.GetText() == lab.TokenForClipboard) Clipboard.Clear(); } catch { } };
            clipTimer.Start();
            Shell("http://127.0.0.1:" + lab.TunnelPort + "/", "");
            footer.Text = "Live Dashboard opened at http://127.0.0.1:" + lab.TunnelPort + "  ·  token on the clipboard for 2 minutes.";
            MessageBox.Show(this, "The Live Dashboard is opening in your browser.\n\nThe access token is on your clipboard:\nclick into the sign-in box, press Ctrl+V, then Sign in.\n\nDo not show the token on the projector. The clipboard is cleared automatically after 2 minutes.", "START SHIVA - Live Dashboard", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        // ------------------------------------------------ Presentation
        void Presentation()
        {
            string file = c.P("presentation", "SHIVA-Interactive-Presentation.html");
            if (bridge.Port > 0) Shell("http://127.0.0.1:" + bridge.Port + "/", "");
            else if (File.Exists(file)) Shell(file, "");
            else { MessageBox.Show(this, "The presentation file is missing:\n" + file, "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Warning); return; }
            footer.Text = "Presentation opened. It runs in OFFLINE SIMULATION unless the live lab is connected.";
            if (busy) return;
            // Prepare the optional live link in the background (never starts the lab by itself).
            Task.Factory.StartNew(delegate
            {
                try
                {
                    LabStatus s = lab.Probe();
                    if (!s.SshOk || !s.LabRunning) { UI(delegate { ApplyStatus(lab.Last); }); return; }
                    string e;
                    if (!s.DashboardRunning) lab.StartDashboard(out e);
                    if (lab.EnsureTunnel(out e)) lab.FetchToken(out e);
                    lab.Probe();
                    UI(delegate { ApplyStatus(lab.Last); if (lab.LiveReady()) footer.Text = "Presentation opened. LIVE LAB is available inside section 6 (switch on 'Live lab')."; });
                }
                catch (Exception ex) { Log.W("prepare live error " + ex.Message); }
            });
        }

        // ------------------------------------------------ Stop Project
        void StopProject()
        {
            if (busy) return;
            DialogResult r = MessageBox.Show(this, "Stop the project?\n\n1. The dashboard stops safely (it restores the R2-R3 link if it was cut).\n2. The network lab containers are stopped (scripts/stop.sh).\n\nThe Ubuntu VM itself stays on. Documents and the offline presentation keep working.", "START SHIVA - Stop Project", MessageBoxButtons.YesNo, MessageBoxIcon.Question);
            if (r != DialogResult.Yes) return;
            Busy(true, "Stopping the project");
            Task.Factory.StartNew(delegate
            {
                string fail = null;
                try
                {
                    LabStatus s = lab.Probe();
                    if (!s.SshOk) fail = "The Ubuntu VM is not reachable, so there is nothing to stop from here.";
                    else
                    {
                        string e;
                        Progress("Stopping the web dashboard (safe link restore)");
                        if (!lab.StopDashboard(out e)) fail = "web-dashboard/stop.sh: " + e;
                        lab.CloseTunnel(); lab.Forget();
                        Progress("Stopping the network lab (scripts/stop.sh)");
                        if (!lab.StopLab(out e)) fail = (fail == null ? "" : fail + "\n") + "scripts/stop.sh: " + e;
                        lab.Probe();
                    }
                }
                catch (Exception ex) { fail = ex.Message; }
                UI(delegate
                {
                    Busy(false, fail == null ? "Project stopped. The Ubuntu VM is still on." : "Stop Project finished with a message.");
                    ApplyStatus(lab.Last);
                    if (fail != null) MessageBox.Show(this, fail, "START SHIVA - Stop Project", MessageBoxButtons.OK, MessageBoxIcon.Information);
                });
            });
        }
    }

    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            Cfg c = Cfg.Load();
            Log.Dir = c.LogDir;
            Log.W("START SHIVA launched from " + c.Root);
            Lab lab = new Lab(c);
            Bridge bridge = new Bridge(lab, c.P("presentation", "SHIVA-Interactive-Presentation.html"));

            if (args.Length > 0 && args[0] == "--selftest") return SelfTest(c, lab, bridge, args.Length > 1 ? args[1] : Path.Combine(c.LogDir, "selftest.txt"));

            bool created;
            using (Mutex m = new Mutex(true, "Local\\SHIVA-Netlab-Launcher", out created))
            {
                if (!created)
                {
                    MessageBox.Show("START SHIVA is already open.", "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return 0;
                }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Application.ThreadException += delegate(object s, ThreadExceptionEventArgs e) { Log.W("UI error " + e.Exception); MessageBox.Show("Unexpected problem: " + e.Exception.Message, "START SHIVA", MessageBoxButtons.OK, MessageBoxIcon.Warning); };
                bridge.Start(c.BridgePort);
                Application.Run(new MainForm(c, lab, bridge));
                bridge.Stop(); lab.CloseTunnel();
            }
            return 0;
        }

        // Non-GUI checks used during verification: files, SSH status, bridge.
        static int SelfTest(Cfg c, Lab lab, Bridge bridge, string outFile)
        {
            StringBuilder sb = new StringBuilder();
            Action<string, bool, string> R = delegate(string name, bool ok, string d) { sb.AppendLine((ok ? "PASS " : "FAIL ") + name + (d != null ? "  (" + d + ")" : "")); };
            R("root", Directory.Exists(c.Root), c.Root);
            R("ssh.exe", File.Exists(c.SshExe), c.SshExe);
            R("ssh key present (external)", File.Exists(c.Key), c.Key);
            R("vmrun + vmx (optional)", lab.VmrunAvailable, c.Vmx);
            string[] docs = { c.P("presentation", "SHIVA-Interactive-Presentation.html"), c.P("paper", "SHIVA-Final-Report.pdf"),
                c.P("presentation", "SHIVA-Presentation.pptx"), c.P("presentation", "SHIVA-Presentation.pdf"), c.P("docs", "Reproduction-Guide.pdf"), c.P("README.md") };
            foreach (string d in docs) R("file " + Path.GetFileName(d), File.Exists(d), null);
            LabStatus s = lab.Probe();
            sb.AppendLine("INFO status: reachable=" + s.VmReachable + " ssh=" + s.SshOk + " host=" + s.Host + " lab=" + s.Lab + " dashboard=" + s.DashboardRunning + " detail=" + s.Detail);
            bool bs = bridge.Start(c.BridgePort + 3);
            R("bridge start", bs, "port " + bridge.Port);
            if (bs)
            {
                try
                {
                    WebClient wc = new WebClient(); wc.Proxy = null;
                    string html = wc.DownloadString("http://127.0.0.1:" + bridge.Port + "/");
                    R("bridge serves presentation", html.Contains("SH!VA Network Automation Lab"), html.Length + " chars");
                    string st = new WebClient().DownloadString("http://127.0.0.1:" + bridge.Port + "/bridge/status");
                    R("bridge status json", st.Contains("\"bridge\":true"), st);
                    try
                    {
                        HttpWebRequest rq = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + bridge.Port + "/bridge/reset"); rq.Method = "POST"; rq.Proxy = null; rq.ContentLength = 0;
                        rq.GetResponse().Close(); R("POST without bridge header refused", false, "was accepted");
                    }
                    catch (WebException we) { HttpWebResponse hr = we.Response as HttpWebResponse; int code = hr != null ? (int)hr.StatusCode : 0; R("POST without bridge header refused", code == 403 || code == 503, "HTTP " + code); }
                }
                catch (Exception ex) { R("bridge http", false, ex.Message); }
                bridge.Stop();
            }
            Directory.CreateDirectory(Path.GetDirectoryName(outFile));
            File.WriteAllText(outFile, sb.ToString());
            return 0;
        }
    }
}
