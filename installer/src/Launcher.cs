// Kung Fu Whale tray launcher.
//
// Starts the local Python service without a console window, opens the browser once the service
// answers /api/ping, and keeps a notification-area icon so the user can reopen, restart or stop
// the app. A random shutdown token is passed to the server so only this launcher can stop it.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("Kung Fu Whale")]
[assembly: AssemblyDescription("Kung Fu Whale tray launcher")]
[assembly: AssemblyProduct("Kung Fu Whale")]

namespace KungFuWhale.Launcher
{
    internal static class Program
    {
        private const string MutexName = @"Local\KungFuWhale.Launcher";
        private const string QuitEventName = @"Local\KungFuWhale.Quit";

        [STAThread]
        private static void Main(string[] args)
        {
            Native.SetProcessDPIAware();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            I18n.SetLanguage(I18n.AutoDetect());

            string installDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            bool quit = HasArgument(args, "--quit");
            bool noOpen = HasArgument(args, "--no-open");

            if (quit)
            {
                Environment.ExitCode = QuitExisting(installDir);
                return;
            }

            bool createdNew;
            using (Mutex mutex = new Mutex(true, MutexName, out createdNew))
            {
                if (!createdNew)
                {
                    OpenWhenReady(installDir, noOpen);
                    return;
                }

                Application.ThreadException += delegate(object sender, ThreadExceptionEventArgs e)
                {
                    ShowFatal(e.Exception, null);
                };
                AppDomain.CurrentDomain.UnhandledException += delegate(object sender, UnhandledExceptionEventArgs e)
                {
                    ShowFatal(e.ExceptionObject as Exception, null);
                };

                using (TrayContext context = new TrayContext(installDir, noOpen))
                {
                    Application.Run(context);
                }
            }
        }

        private static bool HasArgument(string[] args, string value)
        {
            if (args == null) return false;
            foreach (string arg in args)
            {
                if (string.Equals(arg, value, StringComparison.OrdinalIgnoreCase)) return true;
            }
            return false;
        }

        private static void OpenWhenReady(string installDir, bool noOpen)
        {
            int port = LocalHttp.PortFromEnv(installDir);
            for (int i = 0; i < 20; i++)
            {
                if (LocalHttp.Ping(port)) break;
                Thread.Sleep(500);
            }
            if (noOpen) return;
            try
            {
                ProcessUtil.OpenUrl("http://127.0.0.1:" + port + "/");
            }
            catch (Exception ex)
            {
                MessageBox.Show(I18n.F("launcher.openfailed", "http://127.0.0.1:" + port) + "\r\n\r\n" + ex.Message,
                    I18n.T("launcher.open"), MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        /// <summary>Ask a running tray instance to exit cleanly (used by setup and uninstall).</summary>
        private static int QuitExisting(string installDir)
        {
            bool signalled = false;
            try
            {
                using (EventWaitHandle handle = EventWaitHandle.OpenExisting(QuitEventName))
                {
                    handle.Set();
                    signalled = true;
                }
            }
            catch (WaitHandleCannotBeOpenedException) { }
            catch (Exception) { }

            if (!signalled)
            {
                string token = ReadToken(installDir);
                if (!string.IsNullOrEmpty(token))
                    LocalHttp.PostShutdown(LocalHttp.PortFromEnv(installDir), token);
            }

            for (int i = 0; i < 100 && IsLauncherRunning(); i++)
                Thread.Sleep(200);

            if (IsLauncherRunning()) KillLauncher(installDir);
            KillPythonUnder(installDir);
            return 0;
        }

        private static bool IsLauncherRunning()
        {
            try
            {
                using (Mutex existing = Mutex.OpenExisting(MutexName))
                    return true;
            }
            catch (WaitHandleCannotBeOpenedException) { return false; }
            catch (Exception) { return false; }
        }

        private static string ReadToken(string installDir)
        {
            try
            {
                string path = Path.Combine(installDir, "logs", "shutdown.token");
                if (File.Exists(path)) return File.ReadAllText(path).Trim();
            }
            catch { }
            return null;
        }

        private static void KillLauncher(string installDir)
        {
            try
            {
                int self = Process.GetCurrentProcess().Id;
                foreach (Process process in Process.GetProcessesByName("KungFuWhale"))
                {
                    if (process.Id != self && ProcessUtil.RunsFrom(process, installDir))
                    {
                        try { process.Kill(); } catch { }
                    }
                    try { process.Dispose(); } catch { }
                }
            }
            catch { }
        }

        private static void KillPythonUnder(string installDir)
        {
            try
            {
                foreach (Process process in Process.GetProcessesByName("python"))
                {
                    if (ProcessUtil.RunsFrom(process, installDir))
                    {
                        try { ProcessUtil.KillTree(process.Id); } catch { }
                    }
                    try { process.Dispose(); } catch { }
                }
            }
            catch { }
        }

        internal static void ShowFatal(Exception error, string logPath)
        {
            string message = error == null ? I18n.T("launcher.startfailed") : error.Message;
            if (!string.IsNullOrEmpty(logPath)) message += "\r\n\r\n" + I18n.F("error.logpath", logPath);
            MessageBox.Show(message, I18n.T("error.title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }

    internal enum ServiceStatus
    {
        Stopped,
        Starting,
        Running,
        Stopping
    }

    internal sealed class TrayContext : ApplicationContext
    {
        private readonly string _installDir;
        private readonly bool _noOpen;
        private readonly object _gate = new object();
        private readonly Form _marshal = new Form();
        private readonly NotifyIcon _notify = new NotifyIcon();
        private readonly ContextMenuStrip _menu = new ContextMenuStrip();
        private readonly ToolStripMenuItem _openItem;
        private readonly ToolStripMenuItem _startItem;
        private readonly ToolStripMenuItem _folderItem;
        private readonly ToolStripMenuItem _logItem;
        private readonly ToolStripMenuItem _aboutItem;
        private readonly ToolStripMenuItem _quitItem;
        private readonly EventWaitHandle _quitEvent;
        private readonly RegisteredWaitHandle _quitRegistration;

        private Process _server;
        private string _token;
        private string _logPath;
        private StreamWriter _logWriter;
        private int _port;
        private ServiceStatus _status = ServiceStatus.Stopped;
        private bool _quitting;
        private bool _everReady;
        private bool _browserOpened;
        private bool _disposed;

        public TrayContext(string installDir, bool noOpen)
        {
            _installDir = installDir;
            _noOpen = noOpen;
            _port = LocalHttp.PortFromEnv(installDir);

            IntPtr ignored = _marshal.Handle; // create a hidden handle used to marshal thread callbacks
            _marshal.ShowInTaskbar = false;

            _notify.Icon = IconUtil.GetAppIcon();
            _notify.Text = I18n.T("launcher.tip.starting");
            _notify.Visible = true;
            _notify.DoubleClick += delegate { OnOpenClicked(null, EventArgs.Empty); };

            _openItem = CreateItem("launcher.open", true, OnOpenClicked);
            _startItem = CreateItem("launcher.start", false, OnStartClicked);
            _folderItem = CreateItem("launcher.folder", false, delegate { OpenFolder(); });
            _logItem = CreateItem("launcher.log", false, delegate { OpenLog(); });
            _aboutItem = CreateItem("launcher.about", false, delegate { ShowAbout(); });
            _quitItem = CreateItem("launcher.quit", false, delegate { BeginQuit(); });

            _menu.Items.Add(_openItem);
            _menu.Items.Add(_startItem);
            _menu.Items.Add(new ToolStripSeparator());
            _menu.Items.Add(_folderItem);
            _menu.Items.Add(_logItem);
            _menu.Items.Add(new ToolStripSeparator());
            _menu.Items.Add(_aboutItem);
            _menu.Items.Add(_quitItem);
            _menu.ShowImageMargin = false;
            _menu.Font = Theme.Font(9F);
            _notify.ContextMenuStrip = _menu;

            _quitEvent = new EventWaitHandle(false, EventResetMode.AutoReset, @"Local\KungFuWhale.Quit");
            _quitRegistration = ThreadPool.RegisterWaitForSingleObject(_quitEvent,
                delegate { Post(BeginQuit); }, null, Timeout.Infinite, false);

            SetStatus(ServiceStatus.Stopped);
            StartServer();
        }

        private ToolStripMenuItem CreateItem(string textKey, bool bold, EventHandler handler)
        {
            ToolStripMenuItem item = new ToolStripMenuItem(I18n.T(textKey));
            if (bold) item.Font = new Font(item.Font, FontStyle.Bold);
            item.Click += handler;
            return item;
        }

        private void Post(Action action)
        {
            try
            {
                if (_marshal != null && _marshal.IsHandleCreated && !_marshal.IsDisposed)
                    _marshal.BeginInvoke(action);
            }
            catch { }
        }

        private void SetStatus(ServiceStatus status)
        {
            _status = status;
            try
            {
                switch (status)
                {
                    case ServiceStatus.Running:
                        _notify.Text = I18n.T("launcher.tip.running");
                        break;
                    case ServiceStatus.Starting:
                        _notify.Text = I18n.T("launcher.tip.starting");
                        break;
                    case ServiceStatus.Stopping:
                        _notify.Text = I18n.T("launcher.tip.starting");
                        break;
                    default:
                        _notify.Text = I18n.T("launcher.tip.stopped");
                        break;
                }
                _openItem.Enabled = status == ServiceStatus.Running;
                _startItem.Enabled = status == ServiceStatus.Running || status == ServiceStatus.Stopped;
                _startItem.Text = status == ServiceStatus.Running ? I18n.T("launcher.restart") : I18n.T("launcher.start");
                _quitItem.Enabled = status != ServiceStatus.Stopping;
            }
            catch { }
        }

        private void StartServer()
        {
            if (_quitting) return;
            lock (_gate)
            {
                if (_server != null)
                {
                    bool exited;
                    try { exited = _server.HasExited; } catch { exited = true; }
                    if (!exited) return;
                    _server = null;
                }
            }

            if (LocalHttp.Ping(_port))
            {
                _everReady = true;
                _browserOpened = false;
                SetStatus(ServiceStatus.Running);
                if (!_noOpen) OpenPage();
                return;
            }

            string python = Path.Combine(Path.Combine(Path.Combine(_installDir, "runtime"), "Scripts"), "python.exe");
            string appPy = Path.Combine(_installDir, "app.py");
            if (!File.Exists(python) || !File.Exists(appPy))
            {
                SetStatus(ServiceStatus.Stopped);
                MessageBox.Show(I18n.T("launcher.missing"), I18n.T("error.title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            _token = SecurityUtil.NewToken();
            WriteToken(_token);
            EnsureLog();

            Dictionary<string, string> environment = new Dictionary<string, string>();
            environment["KFW_SHUTDOWN_TOKEN"] = _token;
            environment["PYTHONUTF8"] = "1";
            environment["PYTHONIOENCODING"] = "utf-8";
            environment["PYTHONUNBUFFERED"] = "1";
            environment["PYTHONNOUSERSITE"] = "1";

            try
            {
                ProcessStartInfo info = new ProcessStartInfo(python, "-u app.py --no-browser");
                info.UseShellExecute = false;
                info.CreateNoWindow = true;
                info.RedirectStandardOutput = true;
                info.RedirectStandardError = true;
                info.StandardOutputEncoding = new UTF8Encoding(false);
                info.StandardErrorEncoding = new UTF8Encoding(false);
                info.WorkingDirectory = _installDir;
                foreach (KeyValuePair<string, string> pair in environment)
                    info.EnvironmentVariables[pair.Key] = pair.Value;

                Process server = new Process();
                server.StartInfo = info;
                server.OutputDataReceived += delegate(object sender, DataReceivedEventArgs e) { WriteLog("[out] " + e.Data); };
                server.ErrorDataReceived += delegate(object sender, DataReceivedEventArgs e) { WriteLog("[err] " + e.Data); };
                server.Start();
                server.BeginOutputReadLine();
                server.BeginErrorReadLine();

                lock (_gate) { _server = server; }
                WriteLog("[launcher] server started, pid=" + server.Id);
                SetStatus(ServiceStatus.Starting);
                Thread monitor = new Thread(MonitorServer);
                monitor.IsBackground = true;
                monitor.Name = "KungFuWhaleMonitor";
                monitor.Start();
            }
            catch (Exception ex)
            {
                WriteLog("[launcher] failed to start server: " + ex);
                SetStatus(ServiceStatus.Stopped);
                MessageBox.Show(I18n.T("launcher.startfailed") + "\r\n\r\n" + ex.Message,
                    I18n.T("error.title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private void MonitorServer()
        {
            DateTime started = DateTime.UtcNow;
            for (int i = 0; i < 240 && !_quitting; i++)
            {
                Process server;
                lock (_gate) { server = _server; }
                if (server == null) return;

                bool exited;
                try { exited = server.HasExited; } catch { exited = true; }
                if (exited)
                {
                    Post(OnServerExited);
                    return;
                }
                if (LocalHttp.Ping(_port))
                {
                    Post(OnReady);
                    return;
                }
                if ((DateTime.UtcNow - started).TotalSeconds > 120)
                {
                    Post(OnStartTimeout);
                    return;
                }
                Thread.Sleep(500);
            }
        }

        private void OnReady()
        {
            if (_quitting) return;
            _everReady = true;
            SetStatus(ServiceStatus.Running);
            if (!_noOpen && !_browserOpened) OpenPage();
            ShowBalloon(I18n.T("launcher.open"), I18n.T("launcher.ready"), ToolTipIcon.Info);
        }

        private void OnServerExited()
        {
            if (_quitting) return;
            SetStatus(ServiceStatus.Stopped);
            CloseLog();
            ShowBalloon(I18n.T("launcher.tip.stopped"), I18n.T("launcher.stopped"), ToolTipIcon.Warning);
            if (!_everReady) ShowStartupFailure();
        }

        private void OnStartTimeout()
        {
            if (_quitting) return;
            SetStatus(ServiceStatus.Stopped);
            CloseLog();
            MessageBox.Show(I18n.T("launcher.timeout") + "\r\n\r\n" + I18n.F("error.logpath", _logPath),
                I18n.T("error.title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
        }

        private void ShowStartupFailure()
        {
            string message = I18n.T("launcher.startfailed");
            if (!string.IsNullOrEmpty(_logPath)) message += "\r\n\r\n" + I18n.F("error.logpath", _logPath);
            DialogResult result = MessageBox.Show(message + "\r\n\r\n" + I18n.T("launcher.openlog.question"),
                I18n.T("error.title"), MessageBoxButtons.YesNo, MessageBoxIcon.Error);
            if (result == DialogResult.Yes) OpenLog();
        }

        private void OnOpenClicked(object sender, EventArgs e)
        {
            if (_status == ServiceStatus.Running)
                OpenPage();
            else if (_status == ServiceStatus.Stopped)
                StartServer();
        }

        private void OnStartClicked(object sender, EventArgs e)
        {
            if (_status == ServiceStatus.Running)
                RestartService();
            else if (_status == ServiceStatus.Stopped)
                StartServer();
        }

        private void RestartService()
        {
            if (_status != ServiceStatus.Running) return;
            SetStatus(ServiceStatus.Stopping);
            Thread worker = new Thread(delegate()
            {
                StopServerCore(true);
                Post(StartServer);
            });
            worker.IsBackground = true;
            worker.Start();
        }

        private void OpenPage()
        {
            _browserOpened = true;
            try
            {
                ProcessUtil.OpenUrl("http://127.0.0.1:" + _port + "/");
            }
            catch (Exception ex)
            {
                MessageBox.Show(I18n.F("launcher.openfailed", "http://127.0.0.1:" + _port) + "\r\n\r\n" + ex.Message,
                    I18n.T("launcher.open"), MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        private void OpenFolder()
        {
            try { ProcessUtil.OpenUrl(_installDir); } catch { }
        }

        private void OpenLog()
        {
            try
            {
                if (!string.IsNullOrEmpty(_logPath) && File.Exists(_logPath))
                    Process.Start(new ProcessStartInfo("notepad.exe", "\"" + _logPath + "\"") { UseShellExecute = false });
                else
                    ProcessUtil.OpenUrl(Path.Combine(_installDir, "logs"));
            }
            catch
            {
                try { ProcessUtil.OpenUrl(Path.Combine(_installDir, "logs")); } catch { }
            }
        }

        private void ShowAbout()
        {
            MessageBox.Show(I18n.F("launcher.about.body", AppInfo.Version, AppInfo.Website),
                I18n.T("launcher.about"), MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        private void BeginQuit()
        {
            if (_quitting) return;
            _quitting = true;
            SetStatus(ServiceStatus.Stopping);
            try { _notify.Visible = false; } catch { }
            Thread worker = new Thread(delegate()
            {
                StopServerCore(true);
                Post(FinishQuit);
            });
            worker.IsBackground = true;
            worker.Name = "KungFuWhaleQuit";
            worker.Start();
        }

        private void FinishQuit()
        {
            try { _quitRegistration.Unregister(null); } catch { }
            try { _quitEvent.Close(); } catch { }
            try { _notify.Visible = false; _notify.Dispose(); } catch { }
            try { _menu.Dispose(); } catch { }
            try { _marshal.Dispose(); } catch { }
            ExitThread();
        }

        private void StopServerCore(bool graceful)
        {
            Process server;
            lock (_gate)
            {
                server = _server;
                _server = null;
            }
            if (server == null)
            {
                CloseLog();
                return;
            }

            if (graceful && !string.IsNullOrEmpty(_token))
            {
                WriteLog("[launcher] requesting graceful shutdown");
                LocalHttp.PostShutdown(_port, _token);
            }

            bool exited = false;
            try { exited = server.WaitForExit(10000); } catch { }
            if (!exited)
            {
                WriteLog("[launcher] server did not stop in time; terminating");
                try { ProcessUtil.KillTree(server.Id); } catch { }
            }
            try { server.Dispose(); } catch { }
            WriteLog("[launcher] server stopped");
            CloseLog();
            try
            {
                string tokenPath = Path.Combine(Path.Combine(_installDir, "logs"), "shutdown.token");
                if (File.Exists(tokenPath)) File.Delete(tokenPath);
            }
            catch { }
        }

        private void EnsureLog()
        {
            try
            {
                string logDir = Path.Combine(_installDir, "logs");
                Directory.CreateDirectory(logDir);
                string[] existing = Directory.GetFiles(logDir, "app-*.log");
                Array.Sort(existing, StringComparer.OrdinalIgnoreCase);
                int remove = existing.Length - 9;
                for (int i = 0; i < remove; i++)
                {
                    try { File.Delete(existing[i]); } catch { }
                }
                _logPath = Path.Combine(logDir, "app-" + DateTime.Now.ToString("yyyyMMdd-HHmmss") + ".log");
                lock (_gate)
                {
                    if (_logWriter != null) { try { _logWriter.Dispose(); } catch { } }
                    _logWriter = new StreamWriter(new FileStream(_logPath, FileMode.Create, FileAccess.Write, FileShare.ReadWrite), new UTF8Encoding(false));
                    _logWriter.AutoFlush = true;
                }
                WriteLog("[launcher] Kung Fu Whale " + AppInfo.Version + " starting");
            }
            catch { }
        }

        private void WriteLog(string line)
        {
            if (line == null) return;
            lock (_gate)
            {
                if (_logWriter == null) return;
                try { _logWriter.WriteLine("[" + DateTime.Now.ToString("HH:mm:ss.fff") + "] " + line); }
                catch { }
            }
        }

        private void CloseLog()
        {
            lock (_gate)
            {
                if (_logWriter != null)
                {
                    try { _logWriter.Dispose(); } catch { }
                    _logWriter = null;
                }
            }
        }

        private void WriteToken(string token)
        {
            try
            {
                string logDir = Path.Combine(_installDir, "logs");
                Directory.CreateDirectory(logDir);
                File.WriteAllText(Path.Combine(logDir, "shutdown.token"), token, new UTF8Encoding(false));
            }
            catch { }
        }

        private void ShowBalloon(string title, string text, ToolTipIcon icon)
        {
            try
            {
                _notify.BalloonTipTitle = title;
                _notify.BalloonTipText = text;
                _notify.BalloonTipIcon = icon;
                _notify.ShowBalloonTip(4000);
            }
            catch { }
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing && !_disposed)
            {
                _disposed = true;
                _quitting = true;
                try { _quitRegistration.Unregister(null); } catch { }
                try { _quitEvent.Close(); } catch { }
                try { _notify.Visible = false; _notify.Dispose(); } catch { }
                try { _menu.Dispose(); } catch { }
                try { _marshal.Dispose(); } catch { }
                lock (_gate)
                {
                    if (_server != null)
                    {
                        try { if (!_server.HasExited) ProcessUtil.KillTree(_server.Id); } catch { }
                        try { _server.Dispose(); } catch { }
                        _server = null;
                    }
                }
                CloseLog();
            }
            base.Dispose(disposing);
        }
    }
}
