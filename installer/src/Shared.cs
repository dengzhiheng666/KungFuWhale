// Shared helpers for the Kung Fu Whale installer and tray launcher.
// Compiled with the .NET Framework C# 5 compiler, so this file avoids newer language features.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.IO;
using System.Net;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace KungFuWhale
{
    // BuildInfo.Version is supplied by the generated installer/build/VersionInfo.cs file so the
    // product version lives in exactly one place (pyproject.toml).
    internal static class AppInfo
    {
        public const string ProductName = "Kung Fu Whale";
        public const string ProductNameZh = "武鲸";
        public const string DisplayName = "Kung Fu Whale (武鲸)";
        public const string Publisher = "Kung Fu Whale contributors";
        public const string Website = "https://gitee.com/zhihengdeng/kungfu-whale";
        public const string ApiKeysUrl = "https://platform.deepseek.com/api_keys";
        public const string PythonDownloadUrl = "https://www.python.org/downloads/";
        public const string RegistryUninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\KungFuWhale";
        public const string RegistryAppKey = @"Software\KungFuWhale";
        public const string LauncherExe = "KungFuWhale.exe";
        public const string UninstallerExe = "uninstall.exe";
        public const string InstallMarker = "install.json";
        public const string DataEnv = ".env";
        public const string DataSessions = ".sessions";
        public const string DataCheckpoints = ".checkpoints";
        public const string DataMemory = ".memory.json";
        public const string DataHistory = ".chat-history.json";
        public const string DataPrompts = ".system-prompts.json";
        public const string DataCommandRuns = ".command_runs";
        public const string DataStudio = ".kungfu-studio";
        public const string DataVisualTests = ".visual_tests";
        public const string DataLocalSkills = ".kungfu";
        public const int DefaultPort = 8888;
        public const int MinPythonMinor = 12;

        public static string Version
        {
            get { return BuildInfo.Version; }
        }

        public static string DefaultInstallDir
        {
            get
            {
                string programFiles = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
                if (string.IsNullOrEmpty(programFiles)) programFiles = @"C:\Program Files";
                return Path.Combine(programFiles, "KungFuWhale");
            }
        }

        public static string ShortcutName
        {
            get { return I18n.IsChinese ? "武鲸" : "Kung Fu Whale"; }
        }

        public static string UninstallShortcutName
        {
            get { return I18n.IsChinese ? "卸载武鲸" : "Uninstall Kung Fu Whale"; }
        }
    }

    internal static class Native
    {
        [DllImport("user32.dll")]
        public static extern bool SetProcessDPIAware();

        [DllImport("kernel32.dll")]
        public static extern ushort GetUserDefaultUILanguage();

        [DllImport("user32.dll")]
        private static extern bool SetForegroundWindow(IntPtr hWnd);

        public static void BringToFront(IntPtr handle)
        {
            try { SetForegroundWindow(handle); } catch { }
        }
    }

    internal static class Theme
    {
        public static readonly Color Accent = Color.FromArgb(17, 19, 21);
        public static readonly Color AccentDark = Color.FromArgb(0, 0, 0);
        public static readonly Color AccentSoft = Color.FromArgb(244, 244, 245);
        public static readonly Color Ink = Color.FromArgb(20, 22, 24);
        public static readonly Color Muted = Color.FromArgb(100, 104, 108);
        public static readonly Color Surface = Color.White;
        public static readonly Color Footer = Color.FromArgb(247, 247, 248);
        public static readonly Color Border = Color.FromArgb(220, 221, 223);
        public static readonly Color Danger = Color.FromArgb(179, 38, 30);
        public static readonly Color Warning = Color.FromArgb(90, 92, 96);

        public static string UiFontName
        {
            get { return I18n.IsChinese ? "Microsoft YaHei UI" : "Segoe UI"; }
        }

        public static Font Font(float size)
        {
            return new Font(UiFontName, size, FontStyle.Regular, GraphicsUnit.Point);
        }

        public static Font Font(float size, FontStyle style)
        {
            return new Font(UiFontName, size, style, GraphicsUnit.Point);
        }
    }

    /// <summary>Bilingual (Simplified Chinese / English) UI strings.</summary>
    internal static class I18n
    {
        private static string _language = "en";
        private static readonly Dictionary<string, string> En = new Dictionary<string, string>();
        private static readonly Dictionary<string, string> Zh = new Dictionary<string, string>();

        public static string Language { get { return _language; } }
        public static bool IsChinese { get { return _language == "zh"; } }

        public static void SetLanguage(string code)
        {
            _language = (code != null && code.StartsWith("zh", StringComparison.OrdinalIgnoreCase)) ? "zh" : "en";
        }

        public static string AutoDetect()
        {
            try
            {
                CultureInfo culture = CultureInfo.CurrentUICulture;
                if (culture != null && culture.TwoLetterISOLanguageName.Equals("zh", StringComparison.OrdinalIgnoreCase))
                    return "zh";
            }
            catch { }
            try
            {
                if ((Native.GetUserDefaultUILanguage() & 0x3FF) == 0x04)
                    return "zh";
            }
            catch { }
            return "en";
        }

        public static string T(string key)
        {
            Dictionary<string, string> table = _language == "zh" ? Zh : En;
            string value;
            if (table.TryGetValue(key, out value)) return value;
            if (En.TryGetValue(key, out value)) return value;
            return key;
        }

        public static string F(string key, params object[] args)
        {
            try { return string.Format(T(key), args); }
            catch { return T(key); }
        }

        private static void Add(string key, string en, string zh)
        {
            En[key] = en;
            Zh[key] = zh;
        }

        static I18n()
        {
            // --- setup: general ---
            Add("setup.title", "Kung Fu Whale Setup", "武鲸 安装程序");
            Add("brand.name", "Kung Fu Whale", "武鲸");
            Add("welcome.title", "Welcome to Kung Fu Whale", "欢迎使用武鲸");
            Add("welcome.subtitle", "Your local, DeepSeek-powered AI coding assistant", "本地自托管、DeepSeek 驱动的 AI 编程助手");
            Add("welcome.body",
                "This wizard installs Kung Fu Whale with administrator rights. Setup will:\r\n\r\n" +
                "    •  Copy the application into the folder you choose (any drive, including D:)\r\n" +
                "    •  Create an isolated Python environment and install the dependencies\r\n" +
                "    •  Grant your Windows account write access for settings, sessions and logs\r\n" +
                "    •  Add desktop and Start Menu shortcuts and an uninstaller\r\n\r\n" +
                "Kung Fu Whale needs Python 3.12 or newer. Setup checks for it on the next step.",
                "本向导将以管理员权限安装武鲸。安装程序会：\r\n\r\n" +
                "    •  把应用复制到你选择的文件夹（支持任意磁盘，包括 D 盘）\r\n" +
                "    •  创建独立的 Python 运行环境并安装依赖\r\n" +
                "    •  为你的 Windows 账户授予设置、会话与日志的写入权限\r\n" +
                "    •  创建桌面/开始菜单快捷方式与卸载程序\r\n\r\n" +
                "武鲸需要 Python 3.12 或更高版本，安装程序会在下一步检测。");
            Add("welcome.note",
                "Privacy: the service listens on 127.0.0.1 only, and the agent can read and write files only inside the folder you choose.",
                "隐私说明：服务仅监听 127.0.0.1；Agent 只在你选择的工作文件夹内读写文件。");
            Add("license.title", "License Agreement", "许可协议");
            Add("license.body", "Please read the following license agreement. You must accept its terms to install Kung Fu Whale.",
                "请阅读以下许可协议。安装武鲸即表示你接受协议条款。");
            Add("license.accept", "I accept the terms in the License Agreement", "我接受许可协议中的条款");
            Add("license.mustaccept", "Please accept the license agreement to continue.", "请先接受许可协议。");
            Add("python.title", "Python runtime", "Python 运行环境");
            Add("python.body",
                "Kung Fu Whale runs on Python 3.12 or newer. Setup uses your Python only to create an isolated environment; your system Python is not modified.",
                "武鲸需要 Python 3.12 或更高版本。安装程序只用它创建独立运行环境，不会修改系统 Python。");
            Add("python.detected", "Python {0}  ({1}-bit)", "Python {0}（{1} 位）");
            Add("python.path", "Interpreter: {0}", "解释器：{0}");
            Add("python.checking", "Detecting Python…", "正在检测 Python…");
            Add("python.missing",
                "No compatible Python was found. Install Python 3.12 or newer, then click “Detect again”.",
                "未找到兼容的 Python。请安装 Python 3.12 或更高版本，然后点击“重新检测”。");
            Add("python.tooold",
                "The selected interpreter is Python {0}. Version 3.12 or newer is required.",
                "所选解释器为 Python {0}，需要 3.12 或更高版本。");
            Add("python.change", "Choose another…", "选择其他版本…");
            Add("python.detect", "Detect again", "重新检测");
            Add("python.download", "Download Python", "下载 Python");
            Add("python.required", "Please install or select Python 3.12 or newer.", "请安装或选择 Python 3.12 或更高版本。");
            Add("python.browse_filter", "Python interpreter (python.exe)|python.exe|Executables (*.exe)|*.exe", "Python 解释器 (python.exe)|python.exe|可执行文件 (*.exe)|*.exe");
            Add("location.title", "Choose a folder", "选择安装位置");
            Add("location.body",
                "Setup runs with administrator rights and installs the app and its isolated Python environment in this folder. You can choose any drive, including D:. Browse creates a KungFuWhale folder under the parent you pick.",
                "安装程序以管理员权限运行，会把应用及其独立 Python 环境安装到此文件夹。支持任意磁盘（包括 D 盘）；点击“浏览”会在你选择的父文件夹下自动创建 KungFuWhale 文件夹。");
            Add("location.browse", "Browse…", "浏览…");
            Add("location.browseHint", "Choose a parent folder. Setup creates a KungFuWhale folder inside it.",
                "请选择父文件夹；安装程序会在其中创建 KungFuWhale 文件夹。");
            Add("location.free", "Free space: {0} GB", "可用空间：{0} GB");
            Add("location.upgrade", "Version {0} is already installed here. Continuing upgrades the app and keeps .env, sessions and checkpoints.",
                "此处已安装版本 {0}。继续将升级应用，并保留 .env、会话与检查点。");
            Add("location.invalid", "Choose a folder that is not the root of a drive, Windows or System32.", "请选择非磁盘根目录、Windows 或 System32 的文件夹。");
            Add("location.empty", "Please enter an installation folder.", "请输入安装文件夹。");
            Add("location.denied", "Setup cannot write to this folder: {0}", "安装程序无法写入此文件夹：{0}");
            Add("location.space", "At least 300 MB of free disk space is required.", "至少需要 300 MB 可用磁盘空间。");
            Add("options.title", "Installation options", "安装选项");
            Add("options.shortcuts", "Shortcuts", "快捷方式");
            Add("options.desktop", "Create a desktop shortcut", "创建桌面快捷方式");
            Add("options.startmenu", "Create a Start Menu shortcut", "创建开始菜单快捷方式");
            Add("options.launch", "Launch Kung Fu Whale when setup finishes", "安装完成后启动武鲸");
            Add("options.api", "DeepSeek API key (optional)", "DeepSeek API Key（可选）");
            Add("options.api.hint",
                "Saved locally to .env as plain text. You can also add it later on the app's first screen.",
                "仅以明文保存在本机 .env 中；也可以稍后在应用首页填写。");
            Add("options.api.get", "Get an API key", "获取 API Key");
            Add("options.mirror", "Python package source", "Python 软件包源");
            Add("options.mirror.pypi", "PyPI (default)", "PyPI（默认）");
            Add("options.mirror.tsinghua", "Tsinghua mirror (China)", "清华大学镜像（中国）");
            Add("options.mirror.aliyun", "Aliyun mirror (China)", "阿里云镜像（中国）");
            Add("progress.title", "Installing Kung Fu Whale", "正在安装武鲸");
            Add("progress.subtitle", "This usually takes 1–3 minutes, depending on your network speed.", "通常需要 1–3 分钟，具体取决于网络速度。");
            Add("progress.details", "Show details", "显示详细信息");
            Add("progress.cancel", "You can cancel safely until the installation completes.", "安装完成前可以安全取消。");
            Add("progress.working", "Please wait…", "请稍候…");
            Add("step.files", "Copy application files", "复制应用文件");
            Add("step.venv", "Create Python environment", "创建 Python 环境");
            Add("step.deps", "Install Python dependencies", "安装 Python 依赖");
            Add("step.verify", "Verify installation", "验证安装");
            Add("step.shortcuts", "Create shortcuts", "创建快捷方式");
            Add("step.registry", "Register uninstaller", "注册卸载程序");
            Add("step.finish", "Finish", "完成");
            Add("finish.title", "Installation complete", "安装完成");
            Add("finish.body", "Kung Fu Whale is installed in:\r\n{0}", "武鲸已安装到：\r\n{0}");
            Add("finish.launch", "Launch Kung Fu Whale now", "立即启动武鲸");
            Add("finish.open", "Open installation folder", "打开安装文件夹");
            Add("finish.note",
                "The app runs in the notification area. Right-click the whale icon to open it, restart it, or quit.\r\n" +
                "On first launch, enter your DeepSeek API key and choose a working folder.",
                "应用会在通知区域（托盘）运行。右键鲸鱼图标可以打开、重启或退出。\r\n" +
                "首次打开时，请填写 DeepSeek API Key 并选择工作文件夹。");
            Add("error.title", "Installation failed", "安装失败");
            Add("error.retry", "Retry", "重试");
            Add("error.openlog", "Open log", "打开日志");
            Add("error.cancelled", "Installation was cancelled.", "安装已取消。");
            Add("error.logpath", "Log file: {0}", "日志文件：{0}");
            Add("error.python_missing", "Python 3.12 or newer was not found. Install it, then run setup again.", "未找到 Python 3.12 或更高版本。请安装后重新运行安装程序。");
            Add("error.admin", "Setup must run with administrator rights. Right-click the installer and choose “Run as administrator”.",
                "安装程序需要管理员权限。请右键单击安装包并选择“以管理员身份运行”。");
            Add("error.acl", "Setup could not grant your account write access to the install folder. Choose a folder under your user profile or ask your administrator.",
                "安装程序无法为你的账户授予安装文件夹的写入权限。请选择用户目录下的文件夹，或联系管理员。");
            Add("error.openurl", "Could not open the browser automatically. The link has been copied to the clipboard:\r\n{0}",
                "无法自动打开浏览器。链接已复制到剪贴板：\r\n{0}");
            Add("error.venv", "Could not create the Python environment. Make sure Python includes pip (reinstall Python with the default options and try again).",
                "无法创建 Python 环境。请确认 Python 包含 pip（使用默认选项重新安装 Python 后重试）。");
            Add("error.pip", "Dependency installation failed. Check your network connection or choose a different package source, then retry.",
                "依赖安装失败。请检查网络连接或更换软件包源后重试。");
            Add("error.verify", "The installed Python packages could not be verified. See the log for details.", "无法验证已安装的 Python 包，请查看日志了解详情。");
            Add("error.locked", "The installation folder is in use. Close Kung Fu Whale and retry.", "安装文件夹正在使用中。请关闭武鲸后重试。");
            Add("nav.back", "Back", "上一步");
            Add("nav.next", "Next", "下一步");
            Add("nav.install", "Install", "安装");
            Add("nav.cancel", "Cancel", "取消");
            Add("nav.close", "Close", "关闭");
            Add("nav.finish", "Finish", "完成");
            Add("nav.step", "Step {0} of {1}", "第 {0} 步，共 {1} 步");
            Add("cancel.confirm", "Cancel the installation?", "确定要取消安装吗？");
            Add("cancel.confirm.body", "Setup will stop. Files copied so far may remain in the installation folder.", "安装程序将停止，已复制的文件可能保留在安装文件夹中。");
            Add("upgrade.title", "Upgrade", "升级");

            // --- maintenance (same setup executable, existing installation) ---
            Add("maintenance.banner", "Already installed", "已安装");
            Add("maintenance.title", "Kung Fu Whale is already installed", "武鲸已安装");
            Add("maintenance.body",
                "Choose what you want to do. Upgrading keeps your settings, API key and chat history.",
                "请选择要执行的操作。升级会保留你的设置、API Key 与会话记录。");
            Add("maintenance.version", "Version {0}", "版本 {0}");
            Add("maintenance.location", "Installed in: {0}", "安装位置：{0}");
            Add("maintenance.upgrade", "Upgrade / repair", "升级 / 修复");
            Add("maintenance.upgrade.hint", "Keep my settings and update or repair the application files.", "保留设置，更新或修复应用文件。");
            Add("maintenance.uninstall", "Uninstall Kung Fu Whale", "卸载武鲸");
            Add("maintenance.uninstall.hint",
                "Remove the app, shortcuts and Python environment. You can keep your data during uninstall.",
                "删除应用、快捷方式与 Python 环境；卸载时可选择保留数据。");

            // --- uninstall ---
            Add("uninstall.title", "Uninstall Kung Fu Whale", "卸载武鲸");
            Add("uninstall.heading", "Remove Kung Fu Whale from this computer", "从此计算机移除武鲸");
            Add("uninstall.body",
                "Setup will stop the app, then remove its files, shortcuts, Python environment and uninstaller.",
                "卸载程序将停止应用，并删除应用文件、快捷方式、Python 环境与卸载程序。");
            Add("uninstall.keep", "Keep my API key and local data", "保留我的 API Key 与本地数据");
            Add("uninstall.keepnote", "These files stay in: {0}", "这些文件将保留在：{0}");
            Add("uninstall.button", "Uninstall", "卸载");
            Add("uninstall.progress", "Removing Kung Fu Whale…", "正在卸载武鲸…");
            Add("uninstall.done", "Kung Fu Whale has been uninstalled.", "武鲸已卸载。");
            Add("uninstall.done.keep", "The app was removed. Your API key and local data were kept in:\r\n{0}", "应用已移除。你的 API Key 与本地数据保留在：\r\n{0}");
            Add("uninstall.stopping", "Stopping Kung Fu Whale…", "正在停止武鲸…");
            Add("uninstall.shortcuts", "Removing shortcuts…", "正在删除快捷方式…");
            Add("uninstall.files", "Removing application files…", "正在删除应用文件…");
            Add("uninstall.registry", "Removing registry entries…", "正在清理注册表…");
            Add("uninstall.failed", "Uninstall failed: {0}", "卸载失败：{0}");
            Add("uninstall.notfound", "Kung Fu Whale was not found in {0}. Nothing was removed.", "在 {0} 未找到武鲸安装，未删除任何文件。");

            // --- launcher / tray ---
            Add("launcher.tip.running", "Kung Fu Whale — running", "武鲸 — 运行中");
            Add("launcher.tip.starting", "Kung Fu Whale — starting…", "武鲸 — 正在启动…");
            Add("launcher.tip.stopped", "Kung Fu Whale — stopped", "武鲸 — 已停止");
            Add("launcher.open", "Open Kung Fu Whale", "打开武鲸");
            Add("launcher.start", "Start service", "启动服务");
            Add("launcher.restart", "Restart", "重启服务");
            Add("launcher.folder", "Open installation folder", "打开安装文件夹");
            Add("launcher.log", "View log", "查看日志");
            Add("launcher.about", "About", "关于");
            Add("launcher.quit", "Quit", "退出");
            Add("launcher.starting", "Starting Kung Fu Whale…", "正在启动武鲸…");
            Add("launcher.ready", "Kung Fu Whale is running. Click the tray icon to open it.", "武鲸已启动。点击托盘图标即可打开。");
            Add("launcher.stopped", "The local service has stopped. Use “Start service” to start it again.", "本地服务已停止。可在菜单中点击“启动服务”重新启动。");
            Add("launcher.missing", "The local Python environment is missing. Please run the installer again.", "本机 Python 运行环境缺失，请重新运行安装程序。");
            Add("launcher.startfailed", "Kung Fu Whale could not start.", "武鲸启动失败。");
            Add("launcher.timeout", "Kung Fu Whale did not become ready in time. See the log for details.", "武鲸未能在预期时间内启动，请查看日志。");
            Add("launcher.openfailed", "Could not open the browser. Visit {0} manually.", "无法打开浏览器，请手动访问 {0}。");
            Add("launcher.already", "Kung Fu Whale is already running.", "武鲸已在运行。");
            Add("launcher.quit.title", "Quit Kung Fu Whale", "退出武鲸");
            Add("launcher.about.body", "Kung Fu Whale (武鲸) {0}\r\n\r\nA local, DeepSeek-powered AI coding assistant.\r\n{1}",
                "武鲸 · Kung Fu Whale {0}\r\n\r\n本地自托管、DeepSeek 驱动的 AI 编程助手。\r\n{1}");
            Add("launcher.openlog.question", "Kung Fu Whale could not start. Open the log file?", "武鲸启动失败。是否打开日志文件？");
        }
    }

    internal static class IconUtil
    {
        private static Icon _icon;

        public static Icon GetAppIcon()
        {
            if (_icon != null) return _icon;
            try
            {
                Assembly asm = Assembly.GetExecutingAssembly();
                using (Stream stream = asm.GetManifestResourceStream("app.ico"))
                {
                    if (stream != null)
                    {
                        _icon = new Icon(stream);
                        return _icon;
                    }
                }
            }
            catch { }
            try { _icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
            if (_icon == null) _icon = SystemIcons.Application;
            return _icon;
        }

        public static Bitmap GetAppBitmap(int size)
        {
            // Prefer the embedded PNG: Icon.ToBitmap() can misread the PNG-compressed 256px frame
            // of the .ico as raw pixels (which shows up as a noisy banner image).
            try
            {
                using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("app-256.png"))
                {
                    if (stream != null)
                    {
                        using (Image source = Image.FromStream(stream))
                        {
                            Bitmap scaled = new Bitmap(size, size);
                            using (Graphics g = Graphics.FromImage(scaled))
                            {
                                g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                                g.PixelOffsetMode = PixelOffsetMode.HighQuality;
                                g.SmoothingMode = SmoothingMode.HighQuality;
                                g.DrawImage(source, 0, 0, size, size);
                            }
                            return scaled;
                        }
                    }
                }
            }
            catch { }

            try
            {
                int pick = size >= 256 ? 256 : size >= 128 ? 128 : size >= 64 ? 64 : size >= 48 ? 48 : size >= 32 ? 32 : size >= 24 ? 24 : 16;
                using (Icon frame = new Icon(GetAppIcon(), new Size(pick, pick)))
                {
                    Bitmap bitmap = frame.ToBitmap();
                    if (bitmap.Width == size && bitmap.Height == size) return bitmap;
                    Bitmap scaled = new Bitmap(size, size);
                    using (Graphics g = Graphics.FromImage(scaled))
                    {
                        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                        g.DrawImage(bitmap, 0, 0, size, size);
                    }
                    bitmap.Dispose();
                    return scaled;
                }
            }
            catch { }

            Bitmap fallback = new Bitmap(size, size);
            using (Graphics g = Graphics.FromImage(fallback))
            using (Brush b = new SolidBrush(Theme.Accent))
                g.FillRectangle(b, 0, 0, size, size);
            return fallback;
        }
    }

    internal sealed class BrandBanner : Panel
    {
        public string Subtitle = "";
        public bool ShowVersion = true;

        public BrandBanner()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint, true);
            BackColor = Theme.Accent;
            Height = 112;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = System.Drawing.Text.TextRenderingHint.ClearTypeGridFit;
            Rectangle rect = ClientRectangle;
            using (LinearGradientBrush brush = new LinearGradientBrush(rect, Theme.Accent, Theme.AccentDark, LinearGradientMode.Horizontal))
                g.FillRectangle(brush, rect);

            int iconSize = 58;
            int iconTop = (Height - iconSize) / 2;
            try
            {
                using (Bitmap bmp = IconUtil.GetAppBitmap(iconSize))
                    g.DrawImage(bmp, new Rectangle(28, iconTop, iconSize, iconSize));
            }
            catch { }

            int textLeft = 28 + iconSize + 18;
            using (Font titleFont = Theme.Font(18.5F, FontStyle.Bold))
            using (Font subFont = Theme.Font(9.2F))
            using (Brush titleBrush = new SolidBrush(Color.White))
            using (Brush subBrush = new SolidBrush(Color.FromArgb(214, 240, 237)))
            {
                g.DrawString(I18n.T("brand.name"), titleFont, titleBrush, textLeft, 26);
                g.DrawString(string.IsNullOrEmpty(Subtitle) ? I18n.T("welcome.subtitle") : Subtitle,
                    subFont, subBrush, textLeft, 62);
            }

            if (ShowVersion)
            {
                using (Font verFont = Theme.Font(8.8F))
                using (Brush verBrush = new SolidBrush(Color.FromArgb(190, 228, 224)))
                {
                    string version = "v" + AppInfo.Version;
                    SizeF size = g.MeasureString(version, verFont);
                    g.DrawString(version, verFont, verBrush, Width - size.Width - 26, 20);
                }
            }
        }
    }

    internal static class ShortcutUtil
    {
        // IShellLinkW takes Unicode paths, unlike the WScript.Shell convenience wrapper which can
        // fail for redirected/non-ASCII desktop folders (for example OneDrive\桌面).
        [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
        private interface IShellLinkW
        {
            void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile, int cch, IntPtr pfd, uint fFlags);
            void GetIDList(out IntPtr ppidl);
            void SetIDList(IntPtr pidl);
            void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cch);
            void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
            void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cch);
            void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
            void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cch);
            void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
            void GetHotkey(out short pwHotkey);
            void SetHotkey(short wHotkey);
            void GetShowCmd(out int piShowCmd);
            void SetShowCmd(int iShowCmd);
            void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cch, out int piIcon);
            void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
            void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, uint dwReserved);
            void Resolve(IntPtr hwnd, uint fFlags);
            void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
        }

        public static bool TryCreate(string linkPath, string targetPath, string arguments, string workingDir,
            string iconPath, string description, out string error)
        {
            error = null;
            try
            {
                CreateNative(linkPath, targetPath, arguments, workingDir, iconPath, description);
                return true;
            }
            catch (Exception nativeError)
            {
                try
                {
                    CreateWithWScript(linkPath, targetPath, arguments, workingDir, iconPath, description);
                    return true;
                }
                catch (Exception scriptError)
                {
                    error = scriptError.Message;
                    if (!string.IsNullOrEmpty(nativeError.Message)) error = nativeError.Message + " / " + error;
                    return false;
                }
            }
        }

        private static void CreateNative(string linkPath, string targetPath, string arguments, string workingDir,
            string iconPath, string description)
        {
            Type shellLinkType = Type.GetTypeFromCLSID(new Guid("00021401-0000-0000-C000-000000000046"));
            object link = Activator.CreateInstance(shellLinkType);
            try
            {
                IShellLinkW shellLink = (IShellLinkW)link;
                shellLink.SetPath(targetPath);
                shellLink.SetArguments(arguments ?? "");
                shellLink.SetWorkingDirectory(string.IsNullOrEmpty(workingDir) ? Path.GetDirectoryName(targetPath) : workingDir);
                shellLink.SetDescription(description ?? "");
                if (!string.IsNullOrEmpty(iconPath)) shellLink.SetIconLocation(iconPath, 0);
                ((IPersistFile)link).Save(linkPath, true);
            }
            finally
            {
                if (link != null && Marshal.IsComObject(link)) Marshal.FinalReleaseComObject(link);
            }
        }

        public static void CreateWithWScript(string linkPath, string targetPath, string arguments, string workingDir,
            string iconPath, string description)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) throw new InvalidOperationException("WScript.Shell is not available.");
            object shell = null;
            object shortcut = null;
            try
            {
                shell = Activator.CreateInstance(shellType);
                shortcut = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { linkPath });
                Type st = shortcut.GetType();
                st.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetPath });
                st.InvokeMember("Arguments", BindingFlags.SetProperty, null, shortcut, new object[] { arguments ?? "" });
                st.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workingDir ?? "" });
                st.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { (iconPath ?? targetPath) + ",0" });
                st.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { description ?? "" });
                st.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
            }
            finally
            {
                if (shortcut != null && Marshal.IsComObject(shortcut)) Marshal.ReleaseComObject(shortcut);
                if (shell != null && Marshal.IsComObject(shell)) Marshal.ReleaseComObject(shell);
            }
        }

        public static void DeleteIfExists(string path)
        {
            try { if (File.Exists(path)) File.Delete(path); } catch { }
        }
    }

    internal static class ProcessUtil
    {
        public static bool RunCapture(string fileName, string arguments, string workingDir, int timeoutMs, out string output, out int exitCode)
        {
            output = "";
            exitCode = -1;
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(fileName, arguments);
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                psi.StandardOutputEncoding = new UTF8Encoding(false);
                psi.StandardErrorEncoding = new UTF8Encoding(false);
                if (!string.IsNullOrEmpty(workingDir)) psi.WorkingDirectory = workingDir;

                StringBuilder buffer = new StringBuilder();
                object gate = new object();
                DataReceivedEventHandler handler = delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data == null) return;
                    lock (gate) { buffer.AppendLine(e.Data); }
                };

                using (Process process = new Process())
                {
                    process.StartInfo = psi;
                    process.OutputDataReceived += handler;
                    process.ErrorDataReceived += handler;
                    process.Start();
                    process.BeginOutputReadLine();
                    process.BeginErrorReadLine();
                    bool exited = process.WaitForExit(timeoutMs);
                    if (!exited)
                    {
                        try { KillTree(process.Id); } catch { }
                        try { process.WaitForExit(5000); } catch { }
                    }
                    else
                    {
                        process.WaitForExit();
                        exitCode = process.ExitCode;
                    }
                }
                lock (gate) { output = buffer.ToString(); }
                return exitCode == 0;
            }
            catch (Exception ex)
            {
                output = ex.Message;
                return false;
            }
        }

        public static int RunStreaming(string fileName, string arguments, string workingDir, Dictionary<string, string> environment,
            int timeoutMs, Action<string> onLine, out string output)
        {
            output = "";
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(fileName, arguments);
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                psi.StandardOutputEncoding = new UTF8Encoding(false);
                psi.StandardErrorEncoding = new UTF8Encoding(false);
                if (!string.IsNullOrEmpty(workingDir)) psi.WorkingDirectory = workingDir;
                if (environment != null)
                {
                    foreach (KeyValuePair<string, string> pair in environment)
                        psi.EnvironmentVariables[pair.Key] = pair.Value;
                }

                StringBuilder buffer = new StringBuilder();
                object gate = new object();
                DataReceivedEventHandler handler = delegate(object sender, DataReceivedEventArgs e)
                {
                    if (e.Data == null) return;
                    lock (gate) { buffer.AppendLine(e.Data); }
                    if (onLine != null)
                    {
                        try { onLine(e.Data); } catch { }
                    }
                };

                int exitCode = -1;
                using (Process process = new Process())
                {
                    process.StartInfo = psi;
                    process.OutputDataReceived += handler;
                    process.ErrorDataReceived += handler;
                    process.Start();
                    process.BeginOutputReadLine();
                    process.BeginErrorReadLine();
                    bool exited = process.WaitForExit(timeoutMs);
                    if (!exited)
                    {
                        try { KillTree(process.Id); } catch { }
                        try { process.WaitForExit(5000); } catch { }
                        exitCode = -1;
                    }
                    else
                    {
                        process.WaitForExit();
                        exitCode = process.ExitCode;
                    }
                }
                lock (gate) { output = buffer.ToString(); }
                return exitCode;
            }
            catch (Exception ex)
            {
                output = ex.Message;
                return -1;
            }
        }

        public static Process StartHidden(string fileName, string arguments, string workingDir, Dictionary<string, string> environment)
        {
            ProcessStartInfo psi = new ProcessStartInfo(fileName, arguments);
            psi.UseShellExecute = false;
            psi.CreateNoWindow = true;
            if (!string.IsNullOrEmpty(workingDir)) psi.WorkingDirectory = workingDir;
            if (environment != null)
            {
                foreach (KeyValuePair<string, string> pair in environment)
                    psi.EnvironmentVariables[pair.Key] = pair.Value;
            }
            return Process.Start(psi);
        }

        public static void KillTree(int pid)
        {
            if (pid <= 0) return;
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo("taskkill", "/T /F /PID " + pid.ToString(CultureInfo.InvariantCulture));
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                psi.RedirectStandardOutput = true;
                psi.RedirectStandardError = true;
                using (Process p = Process.Start(psi))
                {
                    try { p.WaitForExit(8000); } catch { }
                }
            }
            catch { }
        }

        public static bool RunsFrom(Process process, string folder)
        {
            try
            {
                string path = process.MainModule.FileName;
                if (string.IsNullOrEmpty(path)) return false;
                return path.StartsWith(folder.TrimEnd('\\') + "\\", StringComparison.OrdinalIgnoreCase);
            }
            catch { return false; }
        }

        public static void OpenUrl(string url)
        {
            // An elevated setup must not launch the default browser with an elevated token: Edge
            // rejects that when a normal browser instance is already running. Delegate through the
            // existing Explorer shell first, then fall back to the shell and finally the clipboard.
            if (SecurityUtil.IsElevated())
            {
                try
                {
                    ProcessStartInfo explorer = new ProcessStartInfo("explorer.exe", "\"" + url + "\"");
                    explorer.UseShellExecute = false;
                    explorer.CreateNoWindow = true;
                    Process.Start(explorer);
                    return;
                }
                catch { }
            }
            try
            {
                Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
                return;
            }
            catch { }
            try { Clipboard.SetText(url); } catch { }
            MessageBox.Show(I18n.F("error.openurl", url), I18n.T("error.title"),
                MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        public static bool StartHiddenAndWait(string fileName, string arguments, int timeoutMs)
        {
            try
            {
                ProcessStartInfo psi = new ProcessStartInfo(fileName, arguments);
                psi.UseShellExecute = false;
                psi.CreateNoWindow = true;
                using (Process p = Process.Start(psi))
                {
                    if (p == null) return false;
                    return p.WaitForExit(timeoutMs) && p.ExitCode == 0;
                }
            }
            catch { return false; }
        }
    }

    internal static class ElevatedLaunch
    {
        /// <summary>
        /// Start the tray launcher as the logged-on user, even when setup runs elevated. Explorer
        /// opens a temporary shortcut so the child process inherits the normal user token.
        /// </summary>
        public static bool Launch(string exe, string arguments, string workDir, out string error)
        {
            error = null;
            try
            {
                if (!SecurityUtil.IsElevated())
                {
                    ProcessStartInfo normal = new ProcessStartInfo(exe, arguments ?? "");
                    normal.UseShellExecute = true;
                    normal.WorkingDirectory = workDir;
                    Process.Start(normal);
                    return true;
                }

                string link = Path.Combine(Path.GetTempPath(), "KungFuWhale-launch-" + Guid.NewGuid().ToString("N") + ".lnk");
                string createError;
                if (!ShortcutUtil.TryCreate(link, exe, arguments ?? "", workDir, exe, AppInfo.DisplayName, out createError))
                {
                    error = createError;
                    // Last resort: direct start (may inherit elevation, but the app still runs).
                    ProcessStartInfo direct = new ProcessStartInfo(exe, arguments ?? "");
                    direct.UseShellExecute = true;
                    direct.WorkingDirectory = workDir;
                    Process.Start(direct);
                    return true;
                }
                ProcessStartInfo explorer = new ProcessStartInfo("explorer.exe", "\"" + link + "\"");
                explorer.UseShellExecute = false;
                explorer.CreateNoWindow = true;
                Process.Start(explorer);
                ThreadPool.QueueUserWorkItem(delegate
                {
                    Thread.Sleep(15000);
                    try { if (File.Exists(link)) File.Delete(link); } catch { }
                });
                return true;
            }
            catch (Exception ex)
            {
                error = ex.Message;
                return false;
            }
        }
    }

    internal static class LocalHttp
    {
        public static bool Ping(int port)
        {
            try
            {
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port.ToString(CultureInfo.InvariantCulture) + "/api/ping");
                request.Proxy = null;
                request.Timeout = 1500;
                request.ReadWriteTimeout = 1500;
                request.KeepAlive = false;
                request.Method = "GET";
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                {
                    return response.StatusCode == HttpStatusCode.OK;
                }
            }
            catch { return false; }
        }

        public static bool PostShutdown(int port, string token)
        {
            if (string.IsNullOrEmpty(token)) return false;
            try
            {
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create("http://127.0.0.1:" + port.ToString(CultureInfo.InvariantCulture) + "/api/shutdown");
                request.Proxy = null;
                request.Timeout = 3000;
                request.ReadWriteTimeout = 3000;
                request.KeepAlive = false;
                request.Method = "POST";
                request.ContentLength = 0;
                request.Headers["X-KFW-Token"] = token;
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                {
                    return response.StatusCode == HttpStatusCode.OK;
                }
            }
            catch { return false; }
        }

        public static int PortFromEnv(string installDir)
        {
            try
            {
                string envPath = Path.Combine(installDir, AppInfo.DataEnv);
                if (!File.Exists(envPath)) return AppInfo.DefaultPort;
                foreach (string raw in File.ReadAllLines(envPath))
                {
                    string line = raw.Trim();
                    if (line.StartsWith("#", StringComparison.Ordinal)) continue;
                    int eq = line.IndexOf('=');
                    if (eq <= 0) continue;
                    string key = line.Substring(0, eq).Trim();
                    string value = line.Substring(eq + 1).Trim();
                    if (!key.Equals("LLM_CHAT_PORT", StringComparison.OrdinalIgnoreCase)) continue;
                    int port;
                    if (int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out port) && port >= 1024 && port <= 65535)
                        return port;
                }
            }
            catch { }
            return AppInfo.DefaultPort;
        }
    }

    internal static class SecurityUtil
    {
        public static string NewToken()
        {
            byte[] bytes = new byte[24];
            using (RNGCryptoServiceProvider rng = new RNGCryptoServiceProvider())
                rng.GetBytes(bytes);
            StringBuilder sb = new StringBuilder(bytes.Length * 2);
            foreach (byte b in bytes) sb.Append(b.ToString("x2", CultureInfo.InvariantCulture));
            return sb.ToString();
        }

        public static bool IsElevated()
        {
            try
            {
                using (WindowsIdentity identity = WindowsIdentity.GetCurrent())
                {
                    return new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator);
                }
            }
            catch { return false; }
        }

        /// <summary>
        /// Grant the current Windows account Modify rights on the install folder so the
        /// non-elevated tray/server can keep writing .env, sessions, checkpoints and logs.
        /// </summary>
        public static bool GrantCurrentUserModify(string path, out string error)
        {
            error = null;
            try
            {
                string user = WindowsIdentity.GetCurrent().Name;
                string arguments = "\"" + path + "\" /grant \"" + user + ":(OI)(CI)M\" /T /Q";
                string output;
                int exitCode;
                bool ok = ProcessUtil.RunCapture("icacls.exe", arguments, null, 180000, out output, out exitCode);
                // icacls prints "Failed processing 0 files" on success; rely on the exit code.
                if (!ok || exitCode != 0)
                {
                    error = string.IsNullOrEmpty(output) ? ("icacls exit " + exitCode) : output.Trim();
                    return false;
                }
                return true;
            }
            catch (Exception ex)
            {
                error = ex.Message;
                return false;
            }
        }
    }

    internal sealed class SetupLog : IDisposable
    {
        private readonly object _gate = new object();
        private readonly StreamWriter _writer;
        private readonly string _path;

        public string Path { get { return _path; } }

        public SetupLog(string path)
        {
            _path = string.IsNullOrEmpty(path) ? DefaultPath() : path;
            try
            {
                string dir = System.IO.Path.GetDirectoryName(_path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                // A UTF-8 BOM keeps the log readable in Windows PowerShell 5.1 and older editors.
                _writer = new StreamWriter(new FileStream(_path, FileMode.Append, FileAccess.Write, FileShare.ReadWrite), new UTF8Encoding(true));
                _writer.AutoFlush = true;
            }
            catch
            {
                _path = DefaultPath();
            }
        }

        private static string DefaultPath()
        {
            return System.IO.Path.Combine(System.IO.Path.GetTempPath(),
                "KungFuWhale-Setup-" + DateTime.Now.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture) + ".log");
        }

        public void Write(string message)
        {
            string line = "[" + DateTime.Now.ToString("HH:mm:ss.fff", CultureInfo.InvariantCulture) + "] " + message;
            lock (_gate)
            {
                if (_writer != null)
                {
                    try { _writer.WriteLine(line); } catch { }
                }
            }
        }

        public void Dispose()
        {
            lock (_gate)
            {
                if (_writer != null)
                {
                    try { _writer.Dispose(); } catch { }
                }
            }
        }
    }
}
