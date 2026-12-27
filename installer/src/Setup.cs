// Kung Fu Whale setup: options, Python discovery, install/uninstall engines and shell integration.
// Compiled with the .NET Framework C# 5 compiler (no newer language features).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace KungFuWhale.Setup
{
    internal sealed class SetupOptions
    {
        public bool Uninstall;
        public bool Silent;
        public string Dir;
        public string Python;
        public string Key;
        public string Language;
        public string Mirror = "pypi";
        public bool Desktop = true;
        public bool StartMenu = true;
        public bool Launch;
        public bool LaunchNoOpen;
        public bool KeepData;
        public bool SkipDeps;
        public string SkillsDir;
        public string LogPath;
        public bool Help;

        public static SetupOptions Parse(string[] args)
        {
            SetupOptions options = new SetupOptions();
            if (args == null) return options;

            foreach (string raw in args)
            {
                if (string.IsNullOrEmpty(raw)) continue;
                string arg = raw.Trim();
                string key = arg;
                string value = null;
                int eq = arg.IndexOf('=');
                if (eq > 0)
                {
                    key = arg.Substring(0, eq);
                    value = arg.Substring(eq + 1).Trim();
                }
                key = key.TrimStart('/', '-').ToLowerInvariant();

                switch (key)
                {
                    case "uninstall":
                        options.Uninstall = true;
                        break;
                    case "silent":
                    case "s":
                        options.Silent = true;
                        break;
                    case "dir":
                    case "d":
                        if (!string.IsNullOrEmpty(value)) options.Dir = value.Trim('"');
                        break;
                    case "skillsdir":
                        if (!string.IsNullOrEmpty(value)) options.SkillsDir = value.Trim('"');
                        break;
                    case "python":
                        if (!string.IsNullOrEmpty(value)) options.Python = value.Trim('"');
                        break;
                    case "key":
                        if (value != null) options.Key = value;
                        break;
                    case "lang":
                    case "language":
                        if (!string.IsNullOrEmpty(value)) options.Language = value;
                        break;
                    case "mirror":
                        if (!string.IsNullOrEmpty(value)) options.Mirror = value.ToLowerInvariant();
                        break;
                    case "log":
                        if (!string.IsNullOrEmpty(value)) options.LogPath = value.Trim('"');
                        break;
                    case "launch":
                        options.Launch = true;
                        break;
                    case "noopen":
                        options.LaunchNoOpen = true;
                        break;
                    case "nolaunch":
                        options.Launch = false;
                        break;
                    case "keepdata":
                        options.KeepData = true;
                        break;
                    case "skipdeps":
                        options.SkipDeps = true;
                        break;
                    case "desktop":
                        options.Desktop = !IsFalse(value);
                        break;
                    case "startmenu":
                        options.StartMenu = !IsFalse(value);
                        break;
                    case "help":
                    case "h":
                    case "?":
                        options.Help = true;
                        break;
                }
            }
            return options;
        }

        private static bool IsFalse(string value)
        {
            if (string.IsNullOrEmpty(value)) return false;
            string v = value.Trim().ToLowerInvariant();
            return v == "0" || v == "false" || v == "no" || v == "off";
        }
    }

    internal sealed class PythonInfo
    {
        public string Exe;
        public string Version;
        public int Bits;
        public int Major;
        public int Minor;
        public int Patch;

        public bool Compatible
        {
            get { return Major == 3 && Minor >= AppInfo.MinPythonMinor; }
        }

        public string Display
        {
            get { return Version + " (" + Bits + "-bit)"; }
        }
    }

    internal static class PythonLocator
    {
        public static PythonInfo Probe(string exe, string prefixArgs, SetupLog log)
        {
            if (string.IsNullOrEmpty(exe) || !File.Exists(exe)) return null;
            string code = "import sys,struct;sys.stdout.write('%d.%d.%d|%d|%s' % (sys.version_info[0],sys.version_info[1],sys.version_info[2],struct.calcsize('P')*8,sys.executable))";
            string arguments = (string.IsNullOrEmpty(prefixArgs) ? "" : prefixArgs + " ") + "-c \"" + code + "\"";
            string output;
            int exitCode;
            bool ok = ProcessUtil.RunCapture(exe, arguments, null, 15000, out output, out exitCode);
            if (!ok || exitCode != 0) return null;

            string line = null;
            if (!string.IsNullOrEmpty(output))
            {
                string[] lines = output.Replace("\r", "").Split('\n');
                for (int i = lines.Length - 1; i >= 0; i--)
                {
                    if (lines[i].IndexOf('|') > 0) { line = lines[i].Trim(); break; }
                }
            }
            if (line == null) return null;

            string[] parts = line.Split('|');
            if (parts.Length < 3) return null;
            string[] version = parts[0].Split('.');
            if (version.Length < 3) return null;
            try
            {
                PythonInfo info = new PythonInfo();
                info.Major = int.Parse(version[0], CultureInfo.InvariantCulture);
                info.Minor = int.Parse(version[1], CultureInfo.InvariantCulture);
                info.Patch = int.Parse(version[2], CultureInfo.InvariantCulture);
                info.Version = parts[0];
                info.Bits = int.Parse(parts[1], CultureInfo.InvariantCulture);
                string realExe = parts.Length >= 3 ? parts[2].Trim() : exe;
                if (string.IsNullOrEmpty(realExe) || !File.Exists(realExe)) realExe = exe;
                info.Exe = realExe;
                if (log != null) log.Write("Python candidate: " + info.Version + " (" + info.Bits + "-bit) " + info.Exe);
                return info;
            }
            catch
            {
                return null;
            }
        }

        public static List<PythonInfo> DetectAll(SetupLog log)
        {
            List<string> candidates = new List<string>();
            List<string> prefixes = new List<string>();

            // The official py.exe launcher, when present.
            string windows = Environment.GetFolderPath(Environment.SpecialFolder.Windows);
            string localApps = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            string[] launchers = new string[]
            {
                Path.Combine(windows, "py.exe"),
                Path.Combine(Path.Combine(Path.Combine(localApps, "Programs"), "Python"), Path.Combine("Launcher", "py.exe"))
            };
            foreach (string launcher in launchers)
            {
                if (!File.Exists(launcher)) continue;
                for (int minor = AppInfo.MinPythonMinor; minor <= AppInfo.MinPythonMinor + 2; minor++)
                {
                    candidates.Add(launcher);
                    prefixes.Add("-3." + minor.ToString(CultureInfo.InvariantCulture));
                }
                break;
            }

            AddRegistryCandidates(candidates, prefixes, RegistryHive.LocalMachine, RegistryView.Registry64);
            AddRegistryCandidates(candidates, prefixes, RegistryHive.LocalMachine, RegistryView.Registry32);
            AddRegistryCandidates(candidates, prefixes, RegistryHive.CurrentUser, RegistryView.Registry64);
            AddRegistryCandidates(candidates, prefixes, RegistryHive.CurrentUser, RegistryView.Registry32);

            string path = Environment.GetEnvironmentVariable("PATH");
            if (!string.IsNullOrEmpty(path))
            {
                foreach (string dir in path.Split(';'))
                {
                    string trimmed = dir.Trim().Trim('"');
                    if (trimmed.Length == 0) continue;
                    string exe = Path.Combine(trimmed, "python.exe");
                    if (File.Exists(exe)) { candidates.Add(exe); prefixes.Add(""); }
                }
            }

            List<string> roots = new List<string>();
            roots.Add(Path.Combine(Path.Combine(localApps, "Programs"), "Python"));
            roots.Add(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), ""));
            foreach (string root in roots)
            {
                if (string.IsNullOrEmpty(root) || !Directory.Exists(root)) continue;
                try
                {
                    foreach (string dir in Directory.GetDirectories(root, "Python3*"))
                    {
                        string exe = Path.Combine(dir, "python.exe");
                        if (File.Exists(exe)) { candidates.Add(exe); prefixes.Add(""); }
                    }
                }
                catch { }
            }
            try
            {
                foreach (string dir in Directory.GetDirectories(@"C:\", "Python3*"))
                {
                    string exe = Path.Combine(dir, "python.exe");
                    if (File.Exists(exe)) { candidates.Add(exe); prefixes.Add(""); }
                }
            }
            catch { }

            List<PythonInfo> found = new List<PythonInfo>();
            HashSet<string> seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            for (int i = 0; i < candidates.Count; i++)
            {
                string exe = candidates[i];
                string prefix = prefixes[i];
                string id = exe + "|" + prefix;
                if (!seen.Add(id)) continue;
                PythonInfo info = Probe(exe, prefix, log);
                if (info == null) continue;
                if (!seen.Add("resolved|" + info.Exe)) continue;
                found.Add(info);
            }

            found.Sort(delegate(PythonInfo a, PythonInfo b)
            {
                int scoreA = Score(a);
                int scoreB = Score(b);
                if (scoreA != scoreB) return scoreA.CompareTo(scoreB);
                return CompareVersion(b, a);
            });
            return found;
        }

        public static PythonInfo DetectBest(SetupLog log)
        {
            List<PythonInfo> all = DetectAll(log);
            foreach (PythonInfo info in all)
            {
                if (info.Compatible) return info;
            }
            return null;
        }

        private static int Score(PythonInfo info)
        {
            if (!info.Compatible) return 100;
            if (info.Minor == 12) return 0;
            if (info.Minor == 13) return 1;
            return 2;
        }

        private static int CompareVersion(PythonInfo a, PythonInfo b)
        {
            if (a.Major != b.Major) return a.Major.CompareTo(b.Major);
            if (a.Minor != b.Minor) return a.Minor.CompareTo(b.Minor);
            return a.Patch.CompareTo(b.Patch);
        }

        private static void AddRegistryCandidates(List<string> candidates, List<string> prefixes, RegistryHive hive, RegistryView view)
        {
            try
            {
                using (RegistryKey baseKey = RegistryKey.OpenBaseKey(hive, view))
                using (RegistryKey core = baseKey.OpenSubKey(@"SOFTWARE\Python\PythonCore"))
                {
                    if (core == null) return;
                    foreach (string name in core.GetSubKeyNames())
                    {
                        if (!name.StartsWith("3.", StringComparison.Ordinal)) continue;
                        using (RegistryKey installPath = core.OpenSubKey(name + @"\InstallPath"))
                        {
                            if (installPath == null) continue;
                            string dir = installPath.GetValue(null) as string;
                            if (string.IsNullOrEmpty(dir)) dir = installPath.GetValue("ExecutablePath") as string;
                            if (string.IsNullOrEmpty(dir)) continue;
                            dir = dir.Trim().Trim('"');
                            string exe = dir.EndsWith("python.exe", StringComparison.OrdinalIgnoreCase) ? dir : Path.Combine(dir, "python.exe");
                            if (File.Exists(exe)) { candidates.Add(exe); prefixes.Add(""); }
                        }
                    }
                }
            }
            catch { }
        }
    }

    internal static class AppProcesses
    {
        public static void Stop(string installDir, SetupLog log)
        {
            if (string.IsNullOrEmpty(installDir)) return;
            string launcher = Path.Combine(installDir, AppInfo.LauncherExe);
            if (File.Exists(launcher))
            {
                try
                {
                    log.Write("Asking the tray launcher to quit");
                    Process process = ProcessUtil.StartHidden(launcher, "--quit", installDir, null);
                    if (process != null)
                    {
                        try { process.WaitForExit(20000); } catch { }
                        try { process.Dispose(); } catch { }
                    }
                }
                catch (Exception ex) { log.Write("Launcher quit request failed: " + ex.Message); }
            }

            try
            {
                string pidFile = Path.Combine(installDir, ".app.pid");
                if (File.Exists(pidFile))
                {
                    int pid;
                    if (int.TryParse(File.ReadAllText(pidFile).Trim(), out pid))
                    {
                        try
                        {
                            using (Process process = Process.GetProcessById(pid))
                            {
                                if (ProcessUtil.RunsFrom(process, installDir))
                                {
                                    log.Write("Stopping server process " + pid);
                                    ProcessUtil.KillTree(pid);
                                }
                            }
                        }
                        catch { }
                    }
                }
            }
            catch { }

            KillProcesses("KungFuWhale", installDir, log);
            KillProcesses("python", installDir, log);
            KillProcesses("pythonw", installDir, log);
            Thread.Sleep(400);
        }

        private static void KillProcesses(string name, string installDir, SetupLog log)
        {
            try
            {
                int self = Process.GetCurrentProcess().Id;
                foreach (Process process in Process.GetProcessesByName(name))
                {
                    try
                    {
                        if (process.Id != self && ProcessUtil.RunsFrom(process, installDir))
                        {
                            log.Write("Stopping leftover " + name + " process " + process.Id);
                            ProcessUtil.KillTree(process.Id);
                        }
                    }
                    catch { }
                    finally
                    {
                        try { process.Dispose(); } catch { }
                    }
                }
            }
            catch { }
        }
    }

    internal static class ShellIntegration
    {
        public static void CreateShortcuts(string target, SetupOptions options, SetupLog log)
        {
            string launcher = Path.Combine(target, AppInfo.LauncherExe);
            string uninstaller = Path.Combine(target, AppInfo.UninstallerExe);

            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);

            RemoveShortcuts(log);

            if (options.Desktop)
            {
                string path = Path.Combine(desktop, AppInfo.ShortcutName + ".lnk");
                CreateLink(path, launcher, "", target, launcher, AppInfo.DisplayName, log);
            }
            if (options.StartMenu)
            {
                string path = Path.Combine(programs, AppInfo.ShortcutName + ".lnk");
                CreateLink(path, launcher, "", target, launcher, AppInfo.DisplayName, log);

                if (File.Exists(uninstaller))
                {
                    string uninstallLink = Path.Combine(programs, AppInfo.UninstallShortcutName + ".lnk");
                    CreateLink(uninstallLink, uninstaller, "/uninstall", target, uninstaller, AppInfo.UninstallShortcutName, log);
                }
            }
        }

        private static void CreateLink(string linkPath, string target, string arguments, string workingDir,
            string iconPath, string description, SetupLog log)
        {
            string error;
            if (ShortcutUtil.TryCreate(linkPath, target, arguments, workingDir, iconPath, description, out error))
            {
                log.Write("Shortcut created: " + linkPath);
                return;
            }
            // A missing shortcut must not fail the whole installation (for example when a corporate
            // policy locks the desktop); the Start Menu entry usually still works.
            log.Write("WARNING: could not create shortcut " + linkPath + ": " + error);
        }

        public static void RemoveShortcuts(SetupLog log)
        {
            string desktop = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            string programs = Environment.GetFolderPath(Environment.SpecialFolder.Programs);
            string[] names = new string[] { "Kung Fu Whale", "武鲸", "Uninstall Kung Fu Whale", "卸载武鲸" };
            foreach (string dir in new string[] { desktop, programs })
            {
                foreach (string name in names)
                {
                    string path = Path.Combine(dir, name + ".lnk");
                    try
                    {
                        if (File.Exists(path))
                        {
                            File.Delete(path);
                            if (log != null) log.Write("Removed shortcut: " + path);
                        }
                    }
                    catch { }
                }
            }
        }

        public static void RegisterUninstall(string target, string pythonPath, SetupLog log)
        {
            string launcher = Path.Combine(target, AppInfo.LauncherExe);
            string uninstaller = Path.Combine(target, AppInfo.UninstallerExe);
            string self = Path.GetFullPath(Application.ExecutablePath);
            if (!string.Equals(self, Path.GetFullPath(uninstaller), StringComparison.OrdinalIgnoreCase))
            {
                try
                {
                    File.Copy(Application.ExecutablePath, uninstaller, true);
                    log.Write("Uninstaller copied: " + uninstaller);
                }
                catch (Exception ex) { log.Write("Could not copy uninstaller: " + ex.Message); }
            }

            long size = DirectorySize(target);
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(AppInfo.RegistryUninstallKey))
            {
                key.SetValue("DisplayName", AppInfo.DisplayName);
                key.SetValue("DisplayVersion", AppInfo.Version);
                key.SetValue("Publisher", AppInfo.Publisher);
                key.SetValue("DisplayIcon", iconPath(launcher));
                key.SetValue("InstallLocation", target);
                key.SetValue("InstallDate", DateTime.Now.ToString("yyyyMMdd", CultureInfo.InvariantCulture));
                key.SetValue("UninstallString", "\"" + uninstaller + "\" /uninstall");
                key.SetValue("QuietUninstallString", "\"" + uninstaller + "\" /uninstall /silent");
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                key.SetValue("EstimatedSize", (int)Math.Max(1, size / 1024), RegistryValueKind.DWord);
                key.SetValue("URLInfoAbout", AppInfo.Website);
                key.SetValue("HelpLink", AppInfo.Website);
            }

            using (RegistryKey app = Registry.CurrentUser.CreateSubKey(AppInfo.RegistryAppKey))
            {
                app.SetValue("InstallDir", target);
                app.SetValue("Version", AppInfo.Version);
                app.SetValue("Python", pythonPath ?? "");
                app.SetValue("InstalledAt", DateTime.Now.ToString("s", CultureInfo.InvariantCulture));
            }
            log.Write("Uninstall entry registered.");
        }

        private static string iconPath(string launcher)
        {
            return launcher + ",0";
        }

        public static void RemoveRegistry(SetupLog log)
        {
            try
            {
                Registry.CurrentUser.DeleteSubKeyTree(AppInfo.RegistryUninstallKey, false);
                log.Write("Removed uninstall registry key.");
            }
            catch (Exception ex) { log.Write("Could not remove uninstall key: " + ex.Message); }
            try
            {
                Registry.CurrentUser.DeleteSubKeyTree(AppInfo.RegistryAppKey, false);
            }
            catch { }
        }

        public static bool LooksLikeInstall(string dir)
        {
            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir)) return false;
            if (File.Exists(Path.Combine(dir, AppInfo.InstallMarker))) return true;
            bool hasApp = File.Exists(Path.Combine(dir, "app.py"));
            return hasApp && (File.Exists(Path.Combine(dir, AppInfo.LauncherExe)) || File.Exists(Path.Combine(dir, AppInfo.UninstallerExe)));
        }

        /// <summary>
        /// Find an existing per-user installation from Add/Remove Programs (or the default folder).
        /// Used by the setup executable to offer Upgrade / repair or Uninstall when it is run again.
        /// </summary>
        public static bool TryFindInstalled(out string installDir, out string version)
        {
            installDir = null;
            version = null;
            string dir = null;
            string storedVersion = null;
            try
            {
                using (RegistryKey key = Registry.CurrentUser.OpenSubKey(AppInfo.RegistryUninstallKey))
                {
                    if (key != null)
                    {
                        dir = key.GetValue("InstallLocation") as string;
                        storedVersion = key.GetValue("DisplayVersion") as string;
                    }
                }
            }
            catch { }

            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir))
            {
                string fallback = AppInfo.DefaultInstallDir;
                if (LooksLikeInstall(fallback))
                {
                    dir = fallback;
                    storedVersion = ReadInstalledVersion(fallback) ?? storedVersion;
                }
            }

            if (string.IsNullOrEmpty(dir) || !Directory.Exists(dir) || !LooksLikeInstall(dir)) return false;
            if (string.IsNullOrEmpty(storedVersion)) storedVersion = ReadInstalledVersion(dir) ?? "";
            installDir = dir;
            version = storedVersion;
            return true;
        }

        public static string FindInstallDir()
        {
            try
            {
                using (RegistryKey key = Registry.CurrentUser.OpenSubKey(AppInfo.RegistryUninstallKey))
                {
                    if (key != null)
                    {
                        string dir = key.GetValue("InstallLocation") as string;
                        if (!string.IsNullOrEmpty(dir) && Directory.Exists(dir)) return dir;
                    }
                }
            }
            catch { }
            return AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        }

        private static long DirectorySize(string dir)
        {
            long total = 0;
            try
            {
                foreach (string file in Directory.GetFiles(dir, "*", SearchOption.AllDirectories))
                {
                    try { total += new FileInfo(file).Length; } catch { }
                }
            }
            catch { }
            return total;
        }

        public static void WriteEnv(string target, string apiKey, SetupLog log)
        {
            if (string.IsNullOrEmpty(apiKey)) return;
            string path = Path.Combine(target, AppInfo.DataEnv);
            List<string> lines = new List<string>();
            if (File.Exists(path))
            {
                try { lines.AddRange(File.ReadAllLines(path)); } catch { }
            }
            bool replaced = false;
            for (int i = 0; i < lines.Count; i++)
            {
                string trimmed = lines[i].TrimStart();
                if (trimmed.StartsWith("DEEPSEEK_API_KEY", StringComparison.OrdinalIgnoreCase))
                {
                    int eq = trimmed.IndexOf('=');
                    if (eq > 0 && trimmed.Substring(0, eq).Trim().Equals("DEEPSEEK_API_KEY", StringComparison.OrdinalIgnoreCase))
                    {
                        lines[i] = "DEEPSEEK_API_KEY=" + apiKey;
                        replaced = true;
                    }
                }
            }
            if (!replaced) lines.Add("DEEPSEEK_API_KEY=" + apiKey);
            try
            {
                File.WriteAllLines(path, lines.ToArray(), new UTF8Encoding(false));
                log.Write("Saved API key to .env");
            }
            catch (Exception ex) { log.Write("Could not write .env: " + ex.Message); }
        }

        public static void WriteInstallMarker(string target, string pythonPath, SetupLog log)
        {
            try
            {
                StringBuilder sb = new StringBuilder();
                sb.AppendLine("{");
                sb.AppendLine("  \"product\": \"" + JsonEscape(AppInfo.DisplayName) + "\",");
                sb.AppendLine("  \"version\": \"" + JsonEscape(AppInfo.Version) + "\",");
                sb.AppendLine("  \"installedAt\": \"" + DateTime.Now.ToString("s", CultureInfo.InvariantCulture) + "\",");
                sb.AppendLine("  \"python\": \"" + JsonEscape(pythonPath ?? "") + "\",");
                sb.AppendLine("  \"launcher\": \"" + AppInfo.LauncherExe + "\"");
                sb.AppendLine("}");
                File.WriteAllText(Path.Combine(target, AppInfo.InstallMarker), sb.ToString(), new UTF8Encoding(false));
            }
            catch (Exception ex) { log.Write("Could not write install marker: " + ex.Message); }
        }

        public static string ReadInstalledVersion(string target)
        {
            try
            {
                string path = Path.Combine(target, AppInfo.InstallMarker);
                if (!File.Exists(path)) return null;
                string text = File.ReadAllText(path);
                Match match = Regex.Match(text, "\"version\"\\s*:\\s*\"([^\"]+)\"");
                return match.Success ? match.Groups[1].Value : null;
            }
            catch { return null; }
        }

        private static string JsonEscape(string value)
        {
            if (value == null) return "";
            return value.Replace("\\", "\\\\").Replace("\"", "\\\"");
        }
    }

    internal sealed class InstallEngine
    {
        private readonly SetupOptions _options;
        private readonly SetupLog _log;
        private readonly Action<int, string, string> _onProgress;
        private readonly string _target;
        private int _pipLines;

        public string PythonPath { get; private set; }
        public string Target { get { return _target; } }

        public InstallEngine(SetupOptions options, SetupLog log, Action<int, string, string> onProgress)
        {
            _options = options;
            _log = log;
            _onProgress = onProgress;
            if (string.IsNullOrEmpty(_options.Dir)) _options.Dir = AppInfo.DefaultInstallDir;
            _target = _options.Dir;
        }

        public static int RunSilent(SetupOptions options, SetupLog log)
        {
            if (string.IsNullOrEmpty(options.Dir)) options.Dir = AppInfo.DefaultInstallDir;
            InstallEngine engine = new InstallEngine(options, log, delegate(int percent, string step, string detail)
            {
                log.Write("[" + percent + "%] " + step + (string.IsNullOrEmpty(detail) ? "" : " — " + detail));
            });
            string error = engine.Run();
            if (error != null)
            {
                log.Write("Installation failed: " + error);
                return 1;
            }
            if (options.Launch)
            {
                try { engine.Launch(options.LaunchNoOpen); }
                catch (Exception ex) { log.Write("Could not launch the app: " + ex.Message); }
            }
            log.Write("Installation finished successfully.");
            return 0;
        }

        public string Run()
        {
            try
            {
                _log.Write("Installing to " + _target);
                Report(1, "files", "Preparing installation folder");
                PrepareTarget();
                AppProcesses.Stop(_target, _log);
                Report(3, "files", "Copying application files");
                ExtractPayload();
                Report(22, "venv", "Preparing Python environment");

                if (_options.SkipDeps)
                {
                    Report(40, "venv", "Skipped (offline test mode)");
                    Report(60, "deps", "Skipped (offline test mode)");
                    Report(78, "verify", "Skipped (offline test mode)");
                }
                else
                {
                    PythonInfo python = ResolvePython();
                    PythonPath = python.Exe;
                    CreateVenv(python);
                    InstallDependencies();
                    VerifyInstall();
                }

                Report(82, "shortcuts", "Granting folder access");
                string aclError;
                if (!SecurityUtil.GrantCurrentUserModify(_target, out aclError))
                    throw new InvalidOperationException(I18n.T("error.acl") + "\r\n" + aclError);

                Report(84, "shortcuts", "Creating shortcuts");
                ShellIntegration.WriteEnv(_target, NormalizeKey(_options.Key), _log);
                ShellIntegration.CreateShortcuts(_target, _options, _log);

                Report(90, "registry", "Registering uninstaller");
                ShellIntegration.RegisterUninstall(_target, PythonPath, _log);
                ShellIntegration.WriteInstallMarker(_target, PythonPath, _log);

                Report(94, "registry", "Installing local skills");
                RemoveLegacyBuiltinSkills();
                SeedLocalSkills();

                Report(100, "finish", "Installation complete");
                _log.Write("Installation complete.");
                return null;
            }
            catch (Exception ex)
            {
                _log.Write("ERROR: " + ex);
                return ex.Message;
            }
        }

        public void Launch(bool noOpen = false)
        {
            string launcher = Path.Combine(_target, AppInfo.LauncherExe);
            if (!File.Exists(launcher)) throw new FileNotFoundException("Launcher not found", launcher);
            string error;
            if (!ElevatedLaunch.Launch(launcher, noOpen ? "--no-open" : "", _target, out error))
                throw new InvalidOperationException(error);
            _log.Write("Tray launcher started" + (noOpen ? " (no browser)" : ""));
        }

        private static string NormalizeKey(string key)
        {
            if (string.IsNullOrEmpty(key)) return null;
            string value = key.Replace("\r", "").Replace("\n", "").Trim();
            return value.Length == 0 ? null : value;
        }

        private void PrepareTarget()
        {
            if (string.IsNullOrEmpty(_target)) throw new InvalidOperationException(I18n.T("location.empty"));
            string full = Path.GetFullPath(_target);
            Directory.CreateDirectory(full);
            string probe = Path.Combine(full, ".kfw-write-test");
            File.WriteAllText(probe, "ok");
            File.Delete(probe);
        }

        private void ExtractPayload()
        {
            Assembly assembly = Assembly.GetExecutingAssembly();
            using (Stream stream = assembly.GetManifestResourceStream("payload.zip"))
            {
                if (stream == null) throw new InvalidOperationException("Installer payload is missing.");
                using (ZipArchive archive = new ZipArchive(stream, ZipArchiveMode.Read))
                {
                    int total = archive.Entries.Count;
                    int done = 0;
                    string root = Path.GetFullPath(_target).TrimEnd('\\') + "\\";
                    foreach (ZipArchiveEntry entry in archive.Entries)
                    {
                        if (string.IsNullOrEmpty(entry.Name))
                        {
                            done++;
                            continue;
                        }
                        string relative = entry.FullName.Replace('/', '\\');
                        string destination = Path.GetFullPath(Path.Combine(root, relative));
                        if (!destination.StartsWith(root, StringComparison.OrdinalIgnoreCase))
                            throw new InvalidDataException("Invalid payload entry: " + entry.FullName);
                        string parent = Path.GetDirectoryName(destination);
                        if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);

                        bool keepExistingEnv = entry.Name.Equals(AppInfo.DataEnv, StringComparison.OrdinalIgnoreCase) && File.Exists(destination);
                        if (!keepExistingEnv)
                        {
                            if (File.Exists(destination))
                            {
                                try { File.SetAttributes(destination, FileAttributes.Normal); } catch { }
                            }
                            using (Stream source = entry.Open())
                            using (FileStream output = new FileStream(destination, FileMode.Create, FileAccess.Write, FileShare.None))
                            {
                                source.CopyTo(output);
                            }
                        }
                        done++;
                        if (done % 4 == 0 || done == total)
                        {
                            int percent = 3 + (int)(18.0 * done / Math.Max(1, total));
                            Report(percent, "files", entry.Name);
                        }
                    }
                    _log.Write("Extracted " + done + " payload entries.");
                }
            }
        }

        /// <summary>
        /// Copy bundled local skill seeds into the user's own skills folder. A local skill is
        /// user-editable, so an existing folder is never overwritten by an upgrade or repair.
        /// </summary>
        private void SeedLocalSkills()
        {
            string sourceRoot = Path.Combine(_target, "local_skills");
            if (!Directory.Exists(sourceRoot)) return;
            string skillsRoot = ResolveSkillsDir();
            Directory.CreateDirectory(skillsRoot);
            foreach (string skillDir in Directory.GetDirectories(sourceRoot))
            {
                string name = Path.GetFileName(skillDir);
                string destination = Path.Combine(skillsRoot, name);
                if (Directory.Exists(destination))
                {
                    _log.Write("Local skill already exists; keeping user copy: " + destination);
                    continue;
                }
                string staging = destination + ".installing-" + Guid.NewGuid().ToString("N").Substring(0, 8);
                try
                {
                    CopyDirectory(skillDir, staging);
                    Directory.Move(staging, destination);
                    _log.Write("Installed local skill: " + destination);
                }
                catch
                {
                    try { if (Directory.Exists(staging)) Directory.Delete(staging, true); } catch { }
                    throw;
                }
            }
        }

        private string ResolveSkillsDir()
        {
            if (!string.IsNullOrEmpty(_options.SkillsDir)) return Path.GetFullPath(_options.SkillsDir);
            string profile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
            if (string.IsNullOrEmpty(profile)) profile = Environment.GetEnvironmentVariable("USERPROFILE");
            if (string.IsNullOrEmpty(profile)) throw new InvalidOperationException("Could not locate the user profile for local skills.");
            return Path.Combine(profile, ".kungfu", "skills");
        }

        private static void CopyDirectory(string source, string destination)
        {
            Directory.CreateDirectory(destination);
            foreach (string file in Directory.GetFiles(source, "*", SearchOption.AllDirectories))
            {
                string relative = file.Substring(source.Length).TrimStart(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
                string target = Path.Combine(destination, relative);
                string parent = Path.GetDirectoryName(target);
                if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
                File.Copy(file, target, false);
            }
        }

        private void RemoveLegacyBuiltinSkills()
        {
            string legacy = Path.Combine(_target, "builtin_skill_bundles");
            if (!Directory.Exists(legacy)) return;
            try
            {
                Directory.Delete(legacy, true);
                _log.Write("Removed legacy builtin_skill_bundles folder.");
            }
            catch (Exception ex)
            {
                // A stale read-only bundle must not block an otherwise healthy install.
                _log.Write("Could not remove legacy builtin_skill_bundles folder: " + ex.Message);
            }
        }

        private PythonInfo ResolvePython()
        {
            if (!string.IsNullOrEmpty(_options.Python))
            {
                PythonInfo explicitInfo = PythonLocator.Probe(_options.Python, null, _log);
                if (explicitInfo == null || !explicitInfo.Compatible)
                    throw new InvalidOperationException(I18n.T("python.required"));
                return explicitInfo;
            }
            PythonInfo best = PythonLocator.DetectBest(_log);
            if (best == null) throw new InvalidOperationException(I18n.T("error.python_missing"));
            return best;
        }

        private void CreateVenv(PythonInfo python)
        {
            string runtime = Path.Combine(_target, "runtime");
            string venvPython = Path.Combine(Path.Combine(runtime, "Scripts"), "python.exe");
            if (File.Exists(venvPython)) return;

            if (Directory.Exists(runtime))
            {
                _log.Write("Removing incomplete runtime folder.");
                try { Directory.Delete(runtime, true); }
                catch (Exception ex) { throw new IOException(I18n.T("error.locked") + " " + ex.Message); }
            }

            _log.Write("Creating virtual environment with " + python.Exe);
            Report(26, "venv", "Creating isolated Python environment");
            string output;
            int exitCode = ProcessUtil.RunStreaming(python.Exe,
                "-m venv \"" + runtime + "\"", _target, null, 300000,
                delegate(string line) { _log.Write("[venv] " + line); }, out output);
            if (exitCode != 0 || !File.Exists(venvPython))
            {
                _log.Write("venv output: " + output);
                throw new InvalidOperationException(I18n.T("error.venv") + "\r\n" + Tail(output, 12));
            }
            Report(34, "venv", "Python environment ready");
        }

        private void InstallDependencies()
        {
            string pip = Path.Combine(Path.Combine(Path.Combine(_target, "runtime"), "Scripts"), "python.exe");
            string requirements = Path.Combine(_target, "requirements.txt");
            if (!File.Exists(requirements)) throw new FileNotFoundException("requirements.txt is missing", requirements);

            string mirror = MirrorUrl(_options.Mirror);
            string arguments = "-m pip install --disable-pip-version-check --no-input --progress-bar off";
            if (!string.IsNullOrEmpty(mirror)) arguments += " -i \"" + mirror + "\"";
            arguments += " -r \"" + requirements + "\"";

            Dictionary<string, string> environment = new Dictionary<string, string>();
            environment["PIP_DISABLE_PIP_VERSION_CHECK"] = "1";
            environment["PIP_NO_INPUT"] = "1";
            environment["PYTHONUTF8"] = "1";
            environment["PYTHONIOENCODING"] = "utf-8";

            Report(40, "deps", "Installing openai and imageio-ffmpeg");
            string output;
            int exitCode = ProcessUtil.RunStreaming(pip, arguments, _target, environment, 1800000,
                delegate(string line) { HandlePipLine(line); }, out output);
            if (exitCode != 0) throw new InvalidOperationException(I18n.T("error.pip") + "\r\n" + Tail(output, 16));
            Report(78, "deps", "Dependencies installed");
        }

        private void HandlePipLine(string line)
        {
            if (line == null) return;
            string trimmed = line.Trim();
            if (trimmed.Length == 0) return;
            _log.Write("[pip] " + trimmed);
            if (trimmed.StartsWith("Collecting ", StringComparison.Ordinal) ||
                trimmed.StartsWith("Downloading ", StringComparison.Ordinal) ||
                trimmed.StartsWith("Using cached ", StringComparison.Ordinal))
            {
                _pipLines++;
                int percent = 42 + Math.Min(30, _pipLines * 3);
                Report(percent, "deps", trimmed);
            }
            else if (trimmed.StartsWith("Successfully installed ", StringComparison.Ordinal))
            {
                Report(78, "deps", trimmed);
            }
        }

        private void VerifyInstall()
        {
            string pip = Path.Combine(Path.Combine(Path.Combine(_target, "runtime"), "Scripts"), "python.exe");
            Report(80, "verify", "Checking Python packages");
            string output;
            int exitCode;
            bool ok = ProcessUtil.RunCapture(
                pip,
                "-c \"import openai, tokenizers, imageio_ffmpeg, edge_tts, requests, PIL, numpy, scipy, pypinyin, deepseek_tokens; assert hasattr(tokenizers.Tokenizer, 'encode'); assert deepseek_tokens.count_text('ok') > 0; print('ok')\"",
                _target, 120000, out output, out exitCode);
            if (!ok || exitCode != 0)
            {
                _log.Write("Verification output: " + output);
                throw new InvalidOperationException(I18n.T("error.verify") + "\r\n" + Tail(output, 10));
            }
        }

        private static string MirrorUrl(string mirror)
        {
            if (string.Equals(mirror, "tsinghua", StringComparison.OrdinalIgnoreCase))
                return "https://pypi.tuna.tsinghua.edu.cn/simple";
            if (string.Equals(mirror, "aliyun", StringComparison.OrdinalIgnoreCase))
                return "https://mirrors.aliyun.com/pypi/simple";
            return null;
        }

        private static string Tail(string text, int lines)
        {
            if (string.IsNullOrEmpty(text)) return "";
            string[] all = text.Replace("\r", "").Split('\n');
            int start = Math.Max(0, all.Length - lines);
            StringBuilder sb = new StringBuilder();
            for (int i = start; i < all.Length; i++)
            {
                if (all[i].Trim().Length == 0) continue;
                sb.AppendLine(all[i]);
            }
            return sb.ToString().Trim();
        }

        private void Report(int percent, string step, string detail)
        {
            if (_onProgress != null)
            {
                try { _onProgress(percent, step, detail); } catch { }
            }
        }
    }

    internal sealed class UninstallEngine
    {
        private readonly SetupOptions _options;
        private readonly SetupLog _log;
        private readonly Action<int, string, string> _onProgress;
        private readonly string _target;
        private readonly bool _keepData;

        public string Target { get { return _target; } }

        public UninstallEngine(SetupOptions options, SetupLog log, Action<int, string, string> onProgress)
        {
            _options = options;
            _log = log;
            _onProgress = onProgress;
            _target = string.IsNullOrEmpty(options.Dir) ? ShellIntegration.FindInstallDir() : options.Dir;
            _keepData = options.KeepData;
        }

        public static int RunSilent(SetupOptions options, SetupLog log)
        {
            UninstallEngine engine = new UninstallEngine(options, log, delegate(int percent, string step, string detail)
            {
                log.Write("[" + percent + "%] " + step + (string.IsNullOrEmpty(detail) ? "" : " — " + detail));
            });
            string error = engine.Run();
            if (error != null)
            {
                log.Write("Uninstall failed: " + error);
                return 1;
            }
            log.Write("Uninstall finished.");
            return 0;
        }

        public string Run()
        {
            try
            {
                _log.Write("Uninstalling from " + _target + " (keepData=" + _keepData + ")");
                if (!ShellIntegration.LooksLikeInstall(_target))
                {
                    string missing = I18n.F("uninstall.notfound", _target);
                    _log.Write(missing);
                    return missing;
                }
                Report(5, "stop", "Stopping Kung Fu Whale");
                AppProcesses.Stop(_target, _log);

                Report(18, "shortcuts", "Removing shortcuts");
                ShellIntegration.RemoveShortcuts(_log);

                Report(30, "registry", "Removing registry entries");
                ShellIntegration.RemoveRegistry(_log);

                Report(45, "files", "Removing application files");
                DeleteFiles();

                Report(90, "finish", "Scheduling cleanup");
                ScheduleCleanup();

                Report(100, "finish", "Uninstall complete");
                return null;
            }
            catch (Exception ex)
            {
                _log.Write("ERROR: " + ex);
                return ex.Message;
            }
        }

        private void DeleteFiles()
        {
            string self = Path.GetFullPath(Application.ExecutablePath);
            if (!Directory.Exists(_target)) return;

            string[] entries;
            try { entries = Directory.GetFileSystemEntries(_target); }
            catch (Exception ex) { throw new IOException(ex.Message); }

            foreach (string entry in entries)
            {
                string name = Path.GetFileName(entry);
                if (_keepData && IsUserData(name)) continue;
                if (string.Equals(Path.GetFullPath(entry), self, StringComparison.OrdinalIgnoreCase)) continue;
                try
                {
                    if (Directory.Exists(entry)) Directory.Delete(entry, true);
                    else
                    {
                        try { File.SetAttributes(entry, FileAttributes.Normal); } catch { }
                        File.Delete(entry);
                    }
                }
                catch (Exception ex)
                {
                    throw new IOException(I18n.T("error.locked") + " (" + name + ": " + ex.Message + ")");
                }
            }
        }

        private static bool IsUserData(string name)
        {
            return name.Equals(AppInfo.DataEnv, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataSessions, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataCheckpoints, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataMemory, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataHistory, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataPrompts, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataCommandRuns, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataStudio, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataVisualTests, StringComparison.OrdinalIgnoreCase)
                || name.Equals(AppInfo.DataLocalSkills, StringComparison.OrdinalIgnoreCase);
        }

        private void ScheduleCleanup()
        {
            string self = Path.GetFullPath(Application.ExecutablePath);
            string targetFull = Path.GetFullPath(_target).TrimEnd('\\');
            string installedUninstaller = Path.Combine(targetFull, AppInfo.UninstallerExe);
            string cleanupFile = null;
            if (self.StartsWith(targetFull + "\\", StringComparison.OrdinalIgnoreCase)) cleanupFile = self;
            else if (File.Exists(installedUninstaller)) cleanupFile = installedUninstaller;

            string script;
            if (_keepData)
            {
                if (string.IsNullOrEmpty(cleanupFile)) return;
                script = "Start-Sleep -Seconds 2; Remove-Item -LiteralPath '" + EscapePowerShell(cleanupFile) + "' -Force -ErrorAction SilentlyContinue";
            }
            else
            {
                string dir = EscapePowerShell(_target);
                script = "Start-Sleep -Seconds 2; for ($i = 0; $i -lt 30; $i++) { Remove-Item -LiteralPath '" + dir +
                         "' -Recurse -Force -ErrorAction SilentlyContinue; if (-not (Test-Path -LiteralPath '" + dir +
                         "')) { break }; Start-Sleep -Seconds 1 }";
            }

            try
            {
                string encoded = Convert.ToBase64String(Encoding.Unicode.GetBytes(script));
                ProcessStartInfo info = new ProcessStartInfo("powershell.exe",
                    "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -EncodedCommand " + encoded);
                info.UseShellExecute = false;
                info.CreateNoWindow = true;
                Process.Start(info);
                _log.Write("Cleanup scheduled (keepData=" + _keepData + ").");
            }
            catch (Exception ex)
            {
                _log.Write("PowerShell cleanup failed: " + ex.Message);
                try
                {
                    string command = _keepData
                        ? "/c del /f /q \"" + self + "\""
                        : "/c rmdir /s /q \"" + _target + "\"";
                    ProcessStartInfo info = new ProcessStartInfo("cmd.exe", command);
                    info.UseShellExecute = false;
                    info.CreateNoWindow = true;
                    Process.Start(info);
                }
                catch { }
            }
        }

        private static string EscapePowerShell(string value)
        {
            return value.Replace("'", "''");
        }

        private void Report(int percent, string step, string detail)
        {
            if (_onProgress != null)
            {
                try { _onProgress(percent, step, detail); } catch { }
            }
        }
    }

    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            Native.SetProcessDPIAware();
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            SetupOptions options = SetupOptions.Parse(args);
            I18n.SetLanguage(options.Language ?? I18n.AutoDetect());

            bool uninstall = options.Uninstall || IsUninstallerName();
            using (SetupLog log = new SetupLog(options.LogPath))
            {
                log.Write("Kung Fu Whale setup " + AppInfo.Version + " language=" + I18n.Language +
                          " args=" + string.Join(" ", args ?? new string[0]));
                try
                {
                    if (options.Help)
                    {
                        ShowHelp();
                        return 0;
                    }

                    if (!SecurityUtil.IsElevated())
                    {
                        log.Write("Setup started without administrator rights.");
                        if (!options.Silent)
                        {
                            MessageBox.Show(I18n.T("error.admin"), I18n.T("error.title"),
                                MessageBoxButtons.OK, MessageBoxIcon.Warning);
                        }
                        return 1;
                    }

                    // Running the same setup again on an installed machine offers a maintenance
                    // choice instead of silently reinstalling: upgrade/repair or uninstall.
                    if (!uninstall && !options.Silent)
                    {
                        string installedDir;
                        string installedVersion;
                        if (ShellIntegration.TryFindInstalled(out installedDir, out installedVersion))
                        {
                            log.Write("Existing installation detected at " + installedDir + " (version " + installedVersion + ")");
                            MaintenanceChoice choice = MaintenanceChoice.Cancel;
                            using (MaintenanceForm maintenance = new MaintenanceForm(installedDir, installedVersion))
                            {
                                maintenance.ShowDialog();
                                choice = maintenance.Choice;
                            }
                            log.Write("Maintenance choice: " + choice);
                            if (choice == MaintenanceChoice.Cancel) return 0;
                            options.Dir = installedDir;
                            if (choice == MaintenanceChoice.Uninstall)
                            {
                                options.Uninstall = true;
                                options.KeepData = false;
                                using (UninstallForm form = new UninstallForm(options, log))
                                {
                                    form.ShowDialog();
                                    return form.ExitCode;
                                }
                            }
                        }
                    }

                    if (uninstall)
                    {
                        if (options.Silent) return UninstallEngine.RunSilent(options, log);
                        using (UninstallForm form = new UninstallForm(options, log))
                        {
                            form.ShowDialog();
                            return form.ExitCode;
                        }
                    }

                    if (options.Silent) return InstallEngine.RunSilent(options, log);
                    using (SetupForm form = new SetupForm(options, log))
                    {
                        form.ShowDialog();
                        return form.ExitCode;
                    }
                }
                catch (Exception ex)
                {
                    log.Write("FATAL: " + ex);
                    if (!options.Silent)
                    {
                        MessageBox.Show(ex.Message + "\r\n\r\n" + I18n.F("error.logpath", log.Path),
                            I18n.T("error.title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
                    }
                    return 1;
                }
            }
        }

        private static bool IsUninstallerName()
        {
            try
            {
                return Path.GetFileName(Application.ExecutablePath).Equals(AppInfo.UninstallerExe, StringComparison.OrdinalIgnoreCase);
            }
            catch { return false; }
        }

        private static void ShowHelp()
        {
            string text =
                "Kung Fu Whale Setup " + AppInfo.Version + "\r\n\r\n" +
                "/silent            Run without a user interface\r\n" +
                "/dir=<folder>      Installation folder\r\n" +
                "/skillsdir=<folder> Folder for seeded local skills (default %USERPROFILE%\\.kungfu\\skills)\r\n" +
                "/python=<exe>      Python 3.12+ interpreter\r\n" +
                "/key=<api key>     Save DEEPSEEK_API_KEY to .env\r\n" +
                "/mirror=pypi|tsinghua|aliyun\r\n" +
                "/desktop=0|1       Desktop shortcut\r\n" +
                "/startmenu=0|1     Start Menu shortcut\r\n" +
                "/launch            Launch after a silent install\r\n" +
                "/noopen            With /launch, do not open a browser (used by in-app updates)\r\n" +
                "/skipdeps          Skip venv and pip (offline testing)\r\n" +
                "/log=<file>        Write a log file\r\n" +
                "/lang=zh|en        UI language\r\n" +
                "/uninstall         Run the uninstaller\r\n" +
                "/keepdata          Keep .env and local user data\r\n";
            MessageBox.Show(text, I18n.T("setup.title"), MessageBoxButtons.OK, MessageBoxIcon.Information);
        }
    }
}
