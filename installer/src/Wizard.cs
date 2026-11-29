// Kung Fu Whale setup wizard UI (bilingual) and the matching uninstall UI.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace KungFuWhale.Setup
{
    internal sealed class PageDef
    {
        public Panel View;
        public Func<string> Validate;
        public Action Enter;
    }

    internal sealed class MonoCheckBox : CheckBox
    {
        private const int GlyphSize = 14;

        public MonoCheckBox()
        {
            SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint |
                     ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            FlatStyle = FlatStyle.Flat;
            BackColor = Theme.Surface;
            ForeColor = Theme.Ink;
            AutoSize = true;
            Cursor = Cursors.Hand;
            UseVisualStyleBackColor = false;
        }

        public override Size GetPreferredSize(Size proposedSize)
        {
            Size text = TextRenderer.MeasureText(Text ?? "", Font);
            return new Size(GlyphSize + 8 + text.Width + 2, Math.Max(19, text.Height + 2));
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.Clear(BackColor);
            int top = Math.Max(0, (Height - GlyphSize) / 2);
            Rectangle box = new Rectangle(0, top, GlyphSize, GlyphSize);
            if (Checked)
            {
                using (SolidBrush fill = new SolidBrush(Theme.Accent))
                    e.Graphics.FillRectangle(fill, box);
                using (Pen check = new Pen(Color.White, 2f))
                {
                    check.StartCap = LineCap.Round;
                    check.EndCap = LineCap.Round;
                    e.Graphics.DrawLines(check, new Point[]
                    {
                        new Point(3, top + 7), new Point(6, top + 10), new Point(11, top + 4)
                    });
                }
            }
            else
            {
                using (Pen border = new Pen(Color.FromArgb(132, 134, 138)))
                    e.Graphics.DrawRectangle(border, box);
            }

            int textX = GlyphSize + 8;
            Rectangle textBounds = new Rectangle(textX, 0, Math.Max(0, Width - textX), Height);
            TextRenderer.DrawText(e.Graphics, Text, Font, textBounds, ForeColor,
                TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis);
            if (Focused)
                ControlPaint.DrawFocusRectangle(e.Graphics,
                    new Rectangle(textX, 1, Math.Max(0, Width - textX - 1), Height - 2), ForeColor, BackColor);
        }
    }

    internal sealed class ProgressBarEx : Control
    {
        private int _value;
        private int _maximum = 100;

        public int Value
        {
            get { return _value; }
            set
            {
                int next = Math.Max(0, Math.Min(_maximum, value));
                if (next != _value) { _value = next; Invalidate(); }
            }
        }

        public int Maximum
        {
            get { return _maximum; }
            set { _maximum = Math.Max(1, value); Invalidate(); }
        }

        public ProgressBarEx()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            Height = 10;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Rectangle track = new Rectangle(0, 0, Width - 1, Height - 1);
            using (GraphicsPath path = RoundedRect(track, Height / 2))
            using (Brush trackBrush = new SolidBrush(Color.FromArgb(228, 229, 231)))
                g.FillPath(trackBrush, path);

            int fillWidth = (int)Math.Round((Width - 1) * (double)_value / _maximum);
            if (fillWidth > 0)
            {
                Rectangle fill = new Rectangle(0, 0, Math.Max(Height, fillWidth), Height - 1);
                using (GraphicsPath path = RoundedRect(fill, Height / 2))
                using (Brush fillBrush = new LinearGradientBrush(fill, Theme.Accent, Color.FromArgb(74, 76, 80), LinearGradientMode.Horizontal))
                    g.FillPath(fillBrush, path);
            }
        }

        internal static GraphicsPath RoundedRect(Rectangle rect, int radius)
        {
            int diameter = Math.Max(1, radius * 2);
            GraphicsPath path = new GraphicsPath();
            path.AddArc(rect.X, rect.Y, diameter, diameter, 180, 90);
            path.AddArc(rect.Right - diameter, rect.Y, diameter, diameter, 270, 90);
            path.AddArc(rect.Right - diameter, rect.Bottom - diameter, diameter, diameter, 0, 90);
            path.AddArc(rect.X, rect.Bottom - diameter, diameter, diameter, 90, 90);
            path.CloseFigure();
            return path;
        }
    }

    internal sealed class CheckBadge : Control
    {
        public CheckBadge()
        {
            SetStyle(ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.UserPaint | ControlStyles.SupportsTransparentBackColor, true);
            BackColor = Color.Transparent;
            Size = new Size(64, 64);
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.SmoothingMode = SmoothingMode.AntiAlias;
            Rectangle circle = new Rectangle(1, 1, Width - 3, Height - 3);
            using (Brush fill = new SolidBrush(Theme.AccentSoft))
                g.FillEllipse(fill, circle);
            using (Pen pen = new Pen(Theme.Accent, Math.Max(3f, Width / 14f)))
            {
                pen.StartCap = LineCap.Round;
                pen.EndCap = LineCap.Round;
                PointF a = new PointF(Width * 0.28f, Height * 0.53f);
                PointF b = new PointF(Width * 0.44f, Height * 0.69f);
                PointF c = new PointF(Width * 0.73f, Height * 0.35f);
                g.DrawLines(pen, new PointF[] { a, b, c });
            }
        }
    }

    internal enum MaintenanceChoice
    {
        Cancel,
        Upgrade,
        Uninstall
    }

    /// <summary>
    /// Shown when the setup executable is run on a machine that already has Kung Fu Whale.
    /// This is how the same setup file offers an easy uninstall path.
    /// </summary>
    internal sealed class MaintenanceForm : Form
    {
        public MaintenanceChoice Choice { get; private set; }

        public MaintenanceForm(string installDir, string version)
        {
            Choice = MaintenanceChoice.Cancel;

            Text = I18n.T("setup.title");
            ClientSize = new Size(660, 560);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Theme.Surface;
            Font = Theme.Font(9F);
            AutoScaleMode = AutoScaleMode.Dpi;
            try { Icon = IconUtil.GetAppIcon(); } catch { }

            BrandBanner banner = new BrandBanner();
            banner.Dock = DockStyle.Top;
            banner.Subtitle = I18n.T("maintenance.banner");
            Controls.Add(banner);

            Panel footer = new Panel();
            footer.Dock = DockStyle.Bottom;
            footer.Height = 64;
            footer.BackColor = Theme.Footer;
            footer.Paint += delegate(object sender, PaintEventArgs e)
            {
                using (Pen pen = new Pen(Theme.Border))
                    e.Graphics.DrawLine(pen, 0, 0, footer.Width, 0);
            };
            Controls.Add(footer);

            Panel content = new Panel();
            content.Dock = DockStyle.Fill;
            content.BackColor = Theme.Surface;
            content.Padding = new Padding(30, 24, 30, 8);
            Controls.Add(content);
            content.BringToFront();

            Panel page = new Panel();
            page.Dock = DockStyle.Fill;
            page.BackColor = Theme.Surface;
            content.Controls.Add(page);

            Button cancel = new Button();
            cancel.Text = I18n.T("nav.cancel");
            cancel.FlatStyle = FlatStyle.Flat;
            cancel.FlatAppearance.BorderSize = 0;
            cancel.FlatAppearance.MouseOverBackColor = Color.FromArgb(238, 242, 244);
            cancel.BackColor = Theme.Footer;
            cancel.ForeColor = Theme.Muted;
            cancel.Font = Theme.Font(9F);
            cancel.Cursor = Cursors.Hand;
            cancel.UseVisualStyleBackColor = false;
            cancel.Size = new Size(96, 32);
            cancel.Location = new Point(532, 16);
            cancel.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            cancel.Click += delegate { DialogResult = DialogResult.Cancel; Close(); };
            footer.Controls.Add(cancel);
            CancelButton = cancel;

            Label title = new Label();
            title.Text = I18n.T("maintenance.title");
            title.Font = Theme.Font(16.5F, FontStyle.Bold);
            title.ForeColor = Theme.Ink;
            title.AutoSize = true;
            title.Location = new Point(0, 0);
            page.Controls.Add(title);

            Label body = new Label();
            body.Text = I18n.T("maintenance.body");
            body.Font = Theme.Font(9.2F);
            body.ForeColor = Theme.Muted;
            body.AutoSize = true;
            body.MaximumSize = new Size(600, 0);
            body.Location = new Point(0, 38);
            page.Controls.Add(body);

            Panel status = new Panel();
            status.BackColor = Color.FromArgb(247, 250, 250);
            status.BorderStyle = BorderStyle.FixedSingle;
            status.Location = new Point(0, 84);
            status.Size = new Size(600, 70);
            page.Controls.Add(status);

            Label versionLabel = new Label();
            versionLabel.Text = string.IsNullOrEmpty(version)
                ? I18n.T("brand.name")
                : I18n.F("maintenance.version", version);
            versionLabel.Font = Theme.Font(10.5F, FontStyle.Bold);
            versionLabel.ForeColor = Theme.Ink;
            versionLabel.AutoSize = true;
            versionLabel.Location = new Point(14, 10);
            status.Controls.Add(versionLabel);

            Label locationLabel = new Label();
            locationLabel.Text = I18n.F("maintenance.location", installDir);
            locationLabel.Font = Theme.Font(8.4F);
            locationLabel.ForeColor = Theme.Muted;
            locationLabel.AutoSize = false;
            locationLabel.AutoEllipsis = true;
            locationLabel.Location = new Point(14, 38);
            locationLabel.Size = new Size(566, 20);
            status.Controls.Add(locationLabel);

            Button upgrade = new Button();
            upgrade.Text = I18n.T("maintenance.upgrade");
            upgrade.FlatStyle = FlatStyle.Flat;
            upgrade.FlatAppearance.BorderSize = 0;
            upgrade.FlatAppearance.MouseOverBackColor = Theme.AccentDark;
            upgrade.BackColor = Theme.Accent;
            upgrade.ForeColor = Color.White;
            upgrade.Font = Theme.Font(10.5F, FontStyle.Bold);
            upgrade.Cursor = Cursors.Hand;
            upgrade.UseVisualStyleBackColor = false;
            upgrade.Size = new Size(600, 44);
            upgrade.Location = new Point(0, 168);
            upgrade.Click += delegate
            {
                Choice = MaintenanceChoice.Upgrade;
                DialogResult = DialogResult.OK;
                Close();
            };
            page.Controls.Add(upgrade);
            AcceptButton = upgrade;

            Label upgradeHint = new Label();
            upgradeHint.Text = I18n.T("maintenance.upgrade.hint");
            upgradeHint.Font = Theme.Font(8.6F);
            upgradeHint.ForeColor = Theme.Muted;
            upgradeHint.AutoSize = true;
            upgradeHint.Location = new Point(4, 218);
            page.Controls.Add(upgradeHint);

            Button uninstall = new Button();
            uninstall.Text = I18n.T("maintenance.uninstall");
            uninstall.FlatStyle = FlatStyle.Flat;
            uninstall.FlatAppearance.BorderSize = 1;
            uninstall.FlatAppearance.BorderColor = Theme.Danger;
            uninstall.FlatAppearance.MouseOverBackColor = Color.FromArgb(253, 236, 234);
            uninstall.BackColor = Color.White;
            uninstall.ForeColor = Theme.Danger;
            uninstall.Font = Theme.Font(10.5F);
            uninstall.Cursor = Cursors.Hand;
            uninstall.UseVisualStyleBackColor = false;
            uninstall.Size = new Size(600, 44);
            uninstall.Location = new Point(0, 250);
            uninstall.Click += delegate
            {
                Choice = MaintenanceChoice.Uninstall;
                DialogResult = DialogResult.OK;
                Close();
            };
            page.Controls.Add(uninstall);

            Label uninstallHint = new Label();
            uninstallHint.Text = I18n.T("maintenance.uninstall.hint");
            uninstallHint.Font = Theme.Font(8.6F);
            uninstallHint.ForeColor = Theme.Muted;
            uninstallHint.AutoSize = true;
            uninstallHint.Location = new Point(4, 300);
            page.Controls.Add(uninstallHint);
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (DialogResult != DialogResult.OK) Choice = MaintenanceChoice.Cancel;
            base.OnFormClosing(e);
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly SetupOptions _options;
        private readonly SetupLog _log;
        private readonly List<PageDef> _pages = new List<PageDef>();
        private readonly string[] _stepKeys = new string[] { "files", "venv", "deps", "verify", "shortcuts", "registry", "finish" };

        private BrandBanner _banner;
        private Panel _content;
        private Panel _footer;
        private Label _stepLabel;
        private Label _errorLabel;
        private Button _back;
        private Button _next;
        private Button _cancel;

        private int _index;
        private bool _installing;
        private bool _installFailed;
        private Thread _installThread;
        private InstallEngine _engine;

        private CheckBox _licenseAccept;
        private Label _pythonName;
        private Label _pythonPath;
        private PythonInfo _python;
        private bool _detecting;
        private TextBox _locationBox;
        private Label _locationFree;
        private Label _locationUpgrade;
        private CheckBox _desktopBox;
        private CheckBox _startMenuBox;
        private TextBox _keyBox;
        private ComboBox _mirrorBox;
        private Label[] _stepLabels;
        private ProgressBarEx _bar;
        private CheckBox _detailsCheck;
        private TextBox _detailsBox;
        private Label _progressTitle;
        private Label _progressSubtitle;
        private Label _progressError;
        private Label _finishPath;
        private CheckBox _finishLaunch;

        public int ExitCode { get; set; }

        public SetupForm(SetupOptions options, SetupLog log)
        {
            _options = options;
            _log = log;
            if (string.IsNullOrEmpty(_options.Dir)) _options.Dir = AppInfo.DefaultInstallDir;

            Text = I18n.T("setup.title");
            ClientSize = new Size(840, 620);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Theme.Surface;
            Font = Theme.Font(9F);
            AutoScaleMode = AutoScaleMode.Dpi;
            try { Icon = IconUtil.GetAppIcon(); } catch { }

            _banner = new BrandBanner();
            _banner.Dock = DockStyle.Top;
            _banner.Subtitle = I18n.T("welcome.subtitle");
            Controls.Add(_banner);

            _footer = new Panel();
            _footer.Dock = DockStyle.Bottom;
            _footer.Height = 68;
            _footer.BackColor = Theme.Footer;
            _footer.Paint += delegate(object sender, PaintEventArgs e)
            {
                using (Pen pen = new Pen(Theme.Border))
                    e.Graphics.DrawLine(pen, 0, 0, _footer.Width, 0);
            };
            Controls.Add(_footer);

            _content = new Panel();
            _content.Dock = DockStyle.Fill;
            _content.BackColor = Theme.Surface;
            _content.Padding = new Padding(32, 22, 32, 8);
            Controls.Add(_content);
            _content.BringToFront();

            _stepLabel = new Label();
            _stepLabel.AutoSize = true;
            _stepLabel.ForeColor = Theme.Muted;
            _stepLabel.Font = Theme.Font(8.6F);
            _stepLabel.Location = new Point(32, 15);
            _footer.Controls.Add(_stepLabel);

            _errorLabel = new Label();
            _errorLabel.AutoSize = false;
            _errorLabel.AutoEllipsis = true;
            _errorLabel.ForeColor = Theme.Danger;
            _errorLabel.Font = Theme.Font(8.7F);
            _errorLabel.Location = new Point(32, 37);
            _errorLabel.Size = new Size(430, 20);
            _errorLabel.Visible = false;
            _footer.Controls.Add(_errorLabel);

            _cancel = MakeFlatButton(I18n.T("nav.cancel"), Theme.Footer, Theme.Muted, false);
            _cancel.Size = new Size(96, 32);
            _cancel.Location = new Point(712, 18);
            _cancel.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            _cancel.Click += delegate { RequestClose(); };
            _footer.Controls.Add(_cancel);

            _next = MakeFlatButton(I18n.T("nav.next"), Theme.Accent, Color.White, true);
            _next.Size = new Size(112, 34);
            _next.Location = new Point(590, 17);
            _next.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            _next.Click += delegate { NextClicked(); };
            _footer.Controls.Add(_next);

            _back = MakeFlatButton(I18n.T("nav.back"), Color.White, Theme.Ink, false);
            _back.Size = new Size(96, 34);
            _back.Location = new Point(486, 17);
            _back.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            _back.Click += delegate { if (!_installing && _index > 0) ShowPage(_index - 1); };
            _footer.Controls.Add(_back);

            BuildPages();
            ShowPage(0);
        }

        private static Button MakeFlatButton(string text, Color background, Color foreground, bool accent)
        {
            Button button = new Button();
            button.Text = text;
            button.FlatStyle = FlatStyle.Flat;
            button.FlatAppearance.BorderSize = accent ? 0 : 1;
            button.FlatAppearance.BorderColor = Theme.Border;
            button.FlatAppearance.MouseOverBackColor = accent ? Theme.AccentDark : Color.FromArgb(240, 243, 245);
            button.BackColor = background;
            button.ForeColor = foreground;
            button.Font = Theme.Font(9F, accent ? FontStyle.Bold : FontStyle.Regular);
            button.Cursor = Cursors.Hand;
            button.UseVisualStyleBackColor = false;
            return button;
        }

        private void BuildPages()
        {
            _pages.Add(BuildWelcome());
            _pages.Add(BuildLicense());
            _pages.Add(BuildPython());
            _pages.Add(BuildLocation());
            _pages.Add(BuildOptions());
            _pages.Add(BuildProgress());
            _pages.Add(BuildFinish());
        }

        private Panel NewPage()
        {
            Panel panel = new Panel();
            panel.Dock = DockStyle.Fill;
            panel.BackColor = Theme.Surface;
            return panel;
        }

        private static Label PageTitle(string text)
        {
            Label label = new Label();
            label.Text = text;
            label.Font = Theme.Font(15.5F, FontStyle.Bold);
            label.ForeColor = Theme.Ink;
            label.AutoSize = true;
            label.Location = new Point(0, 0);
            return label;
        }

        private static Label PageBody(string text, int top, int width, float size)
        {
            Label label = new Label();
            label.Text = text;
            label.Font = Theme.Font(size);
            label.ForeColor = Theme.Muted;
            label.AutoSize = true;
            label.MaximumSize = new Size(width, 0);
            label.Location = new Point(0, top);
            return label;
        }

        private PageDef BuildWelcome()
        {
            Panel page = NewPage();
            Label title = PageTitle(I18n.T("welcome.title"));
            page.Controls.Add(title);
            Label body = PageBody(I18n.T("welcome.body"), 48, 728, 9.3F);
            page.Controls.Add(body);

            Panel note = new Panel();
            note.BackColor = Theme.AccentSoft;
            note.Location = new Point(0, 326);
            note.Size = new Size(728, 58);
            Label noteText = new Label();
            noteText.Text = I18n.T("welcome.note");
            noteText.Font = Theme.Font(8.8F);
            noteText.ForeColor = Theme.AccentDark;
            noteText.AutoSize = false;
            noteText.Location = new Point(14, 9);
            noteText.Size = new Size(700, 42);
            note.Controls.Add(noteText);
            page.Controls.Add(note);

            PageDef def = new PageDef();
            def.View = page;
            return def;
        }

        private PageDef BuildLicense()
        {
            Panel page = NewPage();
            page.Controls.Add(PageTitle(I18n.T("license.title")));
            page.Controls.Add(PageBody(I18n.T("license.body"), 46, 728, 9.3F));

            RichTextBox license = new RichTextBox();
            license.Text = LoadLicense();
            license.ReadOnly = true;
            license.BorderStyle = BorderStyle.FixedSingle;
            license.BackColor = Color.FromArgb(250, 251, 252);
            license.Font = new Font("Consolas", 8.4F);
            license.WordWrap = true;
            license.ScrollBars = RichTextBoxScrollBars.Vertical;
            license.Location = new Point(0, 84);
            license.Size = new Size(728, 238);
            page.Controls.Add(license);

            _licenseAccept = new MonoCheckBox();
            _licenseAccept.Text = I18n.T("license.accept");
            _licenseAccept.AutoSize = true;
            _licenseAccept.Location = new Point(0, 336);
            _licenseAccept.Font = Theme.Font(9.2F);
            _licenseAccept.ForeColor = Theme.Ink;
            _licenseAccept.CheckedChanged += delegate { if (_index == 1) UpdateNavigation(); };
            page.Controls.Add(_licenseAccept);

            PageDef def = new PageDef();
            def.View = page;
            def.Validate = delegate
            {
                return _licenseAccept.Checked ? null : I18n.T("license.mustaccept");
            };
            return def;
        }

        private PageDef BuildPython()
        {
            Panel page = NewPage();
            page.Controls.Add(PageTitle(I18n.T("python.title")));
            page.Controls.Add(PageBody(I18n.T("python.body"), 44, 728, 9.3F));

            Panel status = new Panel();
            status.BackColor = Color.FromArgb(247, 250, 250);
            status.BorderStyle = BorderStyle.FixedSingle;
            status.Location = new Point(0, 112);
            status.Size = new Size(728, 88);
            page.Controls.Add(status);

            _pythonName = new Label();
            _pythonName.AutoSize = false;
            _pythonName.Font = Theme.Font(11F, FontStyle.Bold);
            _pythonName.ForeColor = Theme.Ink;
            _pythonName.Location = new Point(14, 13);
            _pythonName.Size = new Size(690, 24);
            status.Controls.Add(_pythonName);

            _pythonPath = new Label();
            _pythonPath.AutoSize = false;
            _pythonPath.AutoEllipsis = true;
            _pythonPath.Font = Theme.Font(8.4F);
            _pythonPath.ForeColor = Theme.Muted;
            _pythonPath.Location = new Point(14, 43);
            _pythonPath.Size = new Size(690, 20);
            status.Controls.Add(_pythonPath);

            Button browse = MakeFlatButton(I18n.T("python.change"), Color.White, Theme.Ink, false);
            browse.Size = new Size(126, 32);
            browse.Location = new Point(0, 218);
            browse.Click += delegate { BrowsePython(); };
            page.Controls.Add(browse);

            Button detect = MakeFlatButton(I18n.T("python.detect"), Color.White, Theme.Ink, false);
            detect.Size = new Size(120, 32);
            detect.Location = new Point(134, 218);
            detect.Click += delegate { DetectPython(); };
            page.Controls.Add(detect);

            LinkLabel download = new LinkLabel();
            download.Text = I18n.T("python.download");
            download.AutoSize = true;
            download.Font = Theme.Font(9F);
            download.LinkColor = Theme.Accent;
            download.ActiveLinkColor = Theme.AccentDark;
            download.Location = new Point(270, 226);
            download.LinkClicked += delegate
            {
                try { ProcessUtil.OpenUrl(AppInfo.PythonDownloadUrl); } catch { }
            };
            page.Controls.Add(download);

            PageDef def = new PageDef();
            def.View = page;
            def.Validate = delegate
            {
                if (_python == null || !_python.Compatible) return I18n.T("python.required");
                return null;
            };
            def.Enter = delegate
            {
                if (_python == null && !_detecting) DetectPython();
                else UpdatePythonUI();
            };
            return def;
        }

        private PageDef BuildLocation()
        {
            Panel page = NewPage();
            page.Controls.Add(PageTitle(I18n.T("location.title")));
            page.Controls.Add(PageBody(I18n.T("location.body"), 44, 728, 9.3F));

            _locationBox = new TextBox();
            _locationBox.Font = Theme.Font(9.5F);
            _locationBox.Location = new Point(0, 108);
            _locationBox.Size = new Size(620, 27);
            _locationBox.Text = _options.Dir;
            _locationBox.TextChanged += delegate { UpdateLocationInfo(); };
            page.Controls.Add(_locationBox);

            Button browse = MakeFlatButton(I18n.T("location.browse"), Color.White, Theme.Ink, false);
            browse.Size = new Size(96, 28);
            browse.Location = new Point(630, 107);
            browse.Click += delegate { BrowseLocation(); };
            page.Controls.Add(browse);

            _locationFree = new Label();
            _locationFree.AutoSize = true;
            _locationFree.ForeColor = Theme.Muted;
            _locationFree.Font = Theme.Font(8.6F);
            _locationFree.Location = new Point(0, 146);
            page.Controls.Add(_locationFree);

            _locationUpgrade = new Label();
            _locationUpgrade.AutoSize = true;
            _locationUpgrade.MaximumSize = new Size(728, 0);
            _locationUpgrade.ForeColor = Theme.Warning;
            _locationUpgrade.Font = Theme.Font(8.8F);
            _locationUpgrade.Location = new Point(0, 172);
            _locationUpgrade.Visible = false;
            page.Controls.Add(_locationUpgrade);

            PageDef def = new PageDef();
            def.View = page;
            def.Validate = delegate { return ValidateLocation(); };
            def.Enter = delegate { UpdateLocationInfo(); };
            return def;
        }

        private PageDef BuildOptions()
        {
            Panel page = NewPage();
            page.Controls.Add(PageTitle(I18n.T("options.title")));

            GroupBox shortcuts = new GroupBox();
            shortcuts.Text = I18n.T("options.shortcuts");
            shortcuts.Font = Theme.Font(9F);
            shortcuts.ForeColor = Theme.Ink;
            shortcuts.Location = new Point(0, 44);
            shortcuts.Size = new Size(728, 84);
            page.Controls.Add(shortcuts);

            _desktopBox = new MonoCheckBox();
            _desktopBox.Text = I18n.T("options.desktop");
            _desktopBox.Checked = _options.Desktop;
            _desktopBox.AutoSize = true;
            _desktopBox.Location = new Point(16, 24);
            shortcuts.Controls.Add(_desktopBox);

            _startMenuBox = new MonoCheckBox();
            _startMenuBox.Text = I18n.T("options.startmenu");
            _startMenuBox.Checked = _options.StartMenu;
            _startMenuBox.AutoSize = true;
            _startMenuBox.Location = new Point(16, 52);
            shortcuts.Controls.Add(_startMenuBox);

            GroupBox api = new GroupBox();
            api.Text = I18n.T("options.api");
            api.Font = Theme.Font(9F);
            api.ForeColor = Theme.Ink;
            api.Location = new Point(0, 138);
            api.Size = new Size(728, 116);
            page.Controls.Add(api);

            _keyBox = new TextBox();
            _keyBox.UseSystemPasswordChar = true;
            _keyBox.Font = Theme.Font(9.5F);
            _keyBox.Location = new Point(16, 28);
            _keyBox.Size = new Size(330, 27);
            api.Controls.Add(_keyBox);

            LinkLabel getKey = new LinkLabel();
            getKey.Text = I18n.T("options.api.get");
            getKey.AutoSize = true;
            getKey.Font = Theme.Font(9F);
            getKey.LinkColor = Theme.Accent;
            getKey.ActiveLinkColor = Theme.AccentDark;
            getKey.Location = new Point(358, 33);
            getKey.LinkClicked += delegate
            {
                try { ProcessUtil.OpenUrl(AppInfo.ApiKeysUrl); } catch { }
            };
            api.Controls.Add(getKey);

            Label hint = new Label();
            hint.Text = I18n.T("options.api.hint");
            hint.Font = Theme.Font(8.5F);
            hint.ForeColor = Theme.Muted;
            hint.AutoSize = true;
            hint.MaximumSize = new Size(690, 0);
            hint.Location = new Point(16, 62);
            api.Controls.Add(hint);

            GroupBox mirror = new GroupBox();
            mirror.Text = I18n.T("options.mirror");
            mirror.Font = Theme.Font(9F);
            mirror.ForeColor = Theme.Ink;
            mirror.Location = new Point(0, 264);
            mirror.Size = new Size(728, 76);
            page.Controls.Add(mirror);

            _mirrorBox = new ComboBox();
            _mirrorBox.DropDownStyle = ComboBoxStyle.DropDownList;
            _mirrorBox.Font = Theme.Font(9.2F);
            _mirrorBox.Location = new Point(16, 28);
            _mirrorBox.Size = new Size(320, 25);
            _mirrorBox.Items.Add(I18n.T("options.mirror.pypi"));
            _mirrorBox.Items.Add(I18n.T("options.mirror.tsinghua"));
            _mirrorBox.Items.Add(I18n.T("options.mirror.aliyun"));
            _mirrorBox.SelectedIndex = 0;
            mirror.Controls.Add(_mirrorBox);

            PageDef def = new PageDef();
            def.View = page;
            def.Validate = delegate
            {
                _options.Desktop = _desktopBox.Checked;
                _options.StartMenu = _startMenuBox.Checked;
                _options.Key = _keyBox.Text.Trim();
                _options.Mirror = _mirrorBox.SelectedIndex == 1 ? "tsinghua" : (_mirrorBox.SelectedIndex == 2 ? "aliyun" : "pypi");
                return null;
            };
            return def;
        }

        private PageDef BuildProgress()
        {
            Panel page = NewPage();
            _progressTitle = PageTitle(I18n.T("progress.title"));
            page.Controls.Add(_progressTitle);

            _progressSubtitle = PageBody(I18n.T("progress.subtitle"), 36, 728, 9F);
            page.Controls.Add(_progressSubtitle);

            _stepLabels = new Label[_stepKeys.Length];
            for (int i = 0; i < _stepKeys.Length; i++)
            {
                Label label = new Label();
                label.AutoSize = true;
                label.Font = Theme.Font(9.2F);
                label.ForeColor = Theme.Muted;
                label.Location = new Point(0, 74 + i * 21);
                page.Controls.Add(label);
                _stepLabels[i] = label;
            }

            _progressError = new Label();
            _progressError.AutoSize = false;
            _progressError.AutoEllipsis = true;
            _progressError.MaximumSize = new Size(728, 0);
            _progressError.Size = new Size(728, 34);
            _progressError.ForeColor = Theme.Danger;
            _progressError.Font = Theme.Font(8.7F);
            _progressError.Location = new Point(0, 226);
            _progressError.Visible = false;
            page.Controls.Add(_progressError);

            _bar = new ProgressBarEx();
            _bar.Location = new Point(0, 270);
            _bar.Size = new Size(728, 10);
            page.Controls.Add(_bar);

            _detailsCheck = new MonoCheckBox();
            _detailsCheck.Text = I18n.T("progress.details");
            _detailsCheck.AutoSize = true;
            _detailsCheck.Font = Theme.Font(8.8F);
            _detailsCheck.ForeColor = Theme.Muted;
            _detailsCheck.Location = new Point(0, 290);
            _detailsCheck.CheckedChanged += delegate { _detailsBox.Visible = _detailsCheck.Checked; };
            page.Controls.Add(_detailsCheck);

            _detailsBox = new TextBox();
            _detailsBox.Multiline = true;
            _detailsBox.ReadOnly = true;
            _detailsBox.ScrollBars = ScrollBars.Vertical;
            _detailsBox.BackColor = Color.FromArgb(248, 250, 251);
            _detailsBox.Font = new Font("Consolas", 7.8F);
            _detailsBox.Location = new Point(0, 314);
            _detailsBox.Size = new Size(728, 82);
            _detailsBox.Visible = false;
            page.Controls.Add(_detailsBox);

            PageDef def = new PageDef();
            def.View = page;
            def.Enter = delegate
            {
                if (!_installing && !_installFailed && _bar.Value == 0) ResetProgress();
            };
            return def;
        }

        private PageDef BuildFinish()
        {
            Panel page = NewPage();
            CheckBadge badge = new CheckBadge();
            badge.Location = new Point(0, 4);
            page.Controls.Add(badge);

            Label title = new Label();
            title.Text = I18n.T("finish.title");
            title.Font = Theme.Font(17F, FontStyle.Bold);
            title.ForeColor = Theme.Ink;
            title.AutoSize = true;
            title.Location = new Point(82, 8);
            page.Controls.Add(title);

            _finishPath = PageBody("", 52, 630, 9.2F);
            _finishPath.Location = new Point(82, 54);
            page.Controls.Add(_finishPath);

            _finishLaunch = new MonoCheckBox();
            _finishLaunch.Text = I18n.T("finish.launch");
            _finishLaunch.Checked = true;
            _finishLaunch.AutoSize = true;
            _finishLaunch.Font = Theme.Font(9.2F);
            _finishLaunch.Location = new Point(0, 132);
            page.Controls.Add(_finishLaunch);

            LinkLabel open = new LinkLabel();
            open.Text = I18n.T("finish.open");
            open.AutoSize = true;
            open.Font = Theme.Font(9F);
            open.LinkColor = Theme.Accent;
            open.ActiveLinkColor = Theme.AccentDark;
            open.Location = new Point(0, 168);
            open.LinkClicked += delegate
            {
                try { ProcessUtil.OpenUrl(_options.Dir); } catch { }
            };
            page.Controls.Add(open);

            Label note = PageBody(I18n.T("finish.note"), 210, 720, 8.8F);
            page.Controls.Add(note);

            PageDef def = new PageDef();
            def.View = page;
            def.Enter = delegate
            {
                _finishPath.Text = I18n.F("finish.body", _options.Dir);
                _finishLaunch.Checked = true;
            };
            return def;
        }

        private void ShowPage(int index)
        {
            _index = index;
            _content.SuspendLayout();
            _content.Controls.Clear();
            _content.Controls.Add(_pages[index].View);
            _content.ResumeLayout();
            _errorLabel.Visible = false;
            if (_pages[index].Enter != null) _pages[index].Enter();
            UpdateNavigation();
        }

        private void UpdateNavigation()
        {
            bool isProgress = _index == 5;
            bool isFinish = _index == 6;

            _back.Visible = !isProgress && !isFinish;
            _back.Enabled = _index > 0 && _index < 5 && !_installing;

            if (isProgress)
            {
                _next.Visible = _installFailed && !_installing;
                _next.Text = I18n.T("error.retry");
                _next.Enabled = _installFailed && !_installing;
                _next.BackColor = Theme.Accent;
            }
            else if (isFinish)
            {
                _next.Visible = true;
                _next.Text = I18n.T("nav.finish");
                _next.Enabled = true;
                _next.BackColor = Theme.Accent;
            }
            else
            {
                _next.Visible = true;
                _next.Text = _index == 4 ? I18n.T("nav.install") : I18n.T("nav.next");
                _next.Enabled = !_installing && !(_index == 2 && _detecting);
                _next.BackColor = Theme.Accent;
            }

            _cancel.Enabled = !_installing;
            _cancel.Text = (isFinish || (isProgress && _installFailed)) ? I18n.T("nav.close") : I18n.T("nav.cancel");
            _cancel.Visible = !isFinish;
            _stepLabel.Text = _index < 5 ? I18n.F("nav.step", _index + 1, 5) : "";

            if (_index == 1 && !_licenseAccept.Checked) _next.Enabled = false;
            _next.BackColor = _next.Enabled ? Theme.Accent : Color.FromArgb(210, 211, 213);
            _next.ForeColor = _next.Enabled ? Color.White : Color.FromArgb(250, 250, 250);
            _back.ForeColor = _back.Enabled ? Theme.Ink : Color.FromArgb(160, 161, 164);
            _cancel.ForeColor = _cancel.Enabled ? Theme.Muted : Color.FromArgb(174, 176, 179);
        }

        private void NextClicked()
        {
            if (_installing) return;
            if (_index == 6)
            {
                if (_finishLaunch.Checked)
                {
                    try { _engine.Launch(); }
                    catch (Exception ex)
                    {
                        MessageBox.Show(ex.Message, I18n.T("error.title"), MessageBoxButtons.OK, MessageBoxIcon.Error);
                        return;
                    }
                }
                Close();
                return;
            }
            if (_index == 5)
            {
                if (_installFailed) StartInstall();
                return;
            }

            PageDef page = _pages[_index];
            if (page.Validate != null)
            {
                string error = page.Validate();
                if (!string.IsNullOrEmpty(error))
                {
                    _errorLabel.Text = error;
                    _errorLabel.Visible = true;
                    return;
                }
            }
            if (_index == 4)
            {
                StartInstall();
                return;
            }
            ShowPage(_index + 1);
        }

        private void RequestClose()
        {
            if (_installing) return;
            if (_index > 0 && _index < 5)
            {
                if (MessageBox.Show(I18n.T("cancel.confirm.body"), I18n.T("cancel.confirm"),
                        MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes)
                    return;
            }
            Close();
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (_installing)
            {
                e.Cancel = true;
                MessageBox.Show(I18n.T("progress.working"), I18n.T("setup.title"), MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            base.OnFormClosing(e);
        }

        private void DetectPython()
        {
            if (_detecting) return;
            _detecting = true;
            _python = null;
            _pythonName.ForeColor = Theme.Muted;
            _pythonName.Text = I18n.T("python.checking");
            _pythonPath.Text = "";
            UpdateNavigation();

            Thread worker = new Thread(delegate()
            {
                PythonInfo info = null;
                try
                {
                    if (!string.IsNullOrEmpty(_options.Python)) info = PythonLocator.Probe(_options.Python, null, _log);
                    if (info == null) info = PythonLocator.DetectBest(_log);
                }
                catch (Exception ex) { _log.Write("Python detection failed: " + ex.Message); }
                try
                {
                    BeginInvoke(new Action(delegate()
                    {
                        _detecting = false;
                        _python = info;
                        UpdatePythonUI();
                    }));
                }
                catch { }
            });
            worker.IsBackground = true;
            worker.Name = "PythonDetection";
            worker.Start();
        }

        private void UpdatePythonUI()
        {
            if (_python == null)
            {
                _pythonName.Text = I18n.T("python.missing");
                _pythonName.ForeColor = Theme.Danger;
                _pythonPath.Text = "";
            }
            else if (!_python.Compatible)
            {
                _pythonName.Text = I18n.F("python.tooold", _python.Version);
                _pythonName.ForeColor = Theme.Danger;
                _pythonPath.Text = I18n.F("python.path", _python.Exe);
            }
            else
            {
                _pythonName.Text = I18n.F("python.detected", _python.Version, _python.Bits);
                _pythonName.ForeColor = Theme.AccentDark;
                _pythonPath.Text = I18n.F("python.path", _python.Exe);
            }
            UpdateNavigation();
        }

        private void BrowsePython()
        {
            using (OpenFileDialog dialog = new OpenFileDialog())
            {
                dialog.Title = I18n.T("python.title");
                dialog.Filter = I18n.T("python.browse_filter");
                dialog.CheckFileExists = true;
                if (dialog.ShowDialog(this) != DialogResult.OK) return;

                PythonInfo info = PythonLocator.Probe(dialog.FileName, null, _log);
                if (info == null || !info.Compatible)
                {
                    string version = info == null ? "" : info.Version;
                    MessageBox.Show(I18n.F("python.tooold", string.IsNullOrEmpty(version) ? "?" : version),
                        I18n.T("python.title"), MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
                _options.Python = info.Exe;
                _python = info;
                UpdatePythonUI();
            }
        }

        private void UpdateLocationInfo()
        {
            string dir = _locationBox.Text.Trim();
            _locationFree.Text = "";
            _locationUpgrade.Visible = false;
            if (dir.Length == 0) return;
            try
            {
                string full = Path.GetFullPath(dir);
                string root = Path.GetPathRoot(full);
                DriveInfo drive = new DriveInfo(root);
                double gb = drive.AvailableFreeSpace / (1024.0 * 1024.0 * 1024.0);
                _locationFree.Text = I18n.F("location.free", gb.ToString("0.#"));
            }
            catch { }

            try
            {
                string full = Path.GetFullPath(dir);
                string version = ShellIntegration.ReadInstalledVersion(full);
                if (!string.IsNullOrEmpty(version))
                {
                    _locationUpgrade.Text = I18n.F("location.upgrade", version);
                    _locationUpgrade.Visible = true;
                }
            }
            catch { }
        }

        private static string WithInstallFolder(string parent)
        {
            if (string.IsNullOrEmpty(parent)) return AppInfo.DefaultInstallDir;
            string trimmed = parent.TrimEnd('\\');
            if (trimmed.Length == 0) return AppInfo.DefaultInstallDir;
            string leaf = Path.GetFileName(trimmed);
            if (string.Equals(leaf, "KungFuWhale", StringComparison.OrdinalIgnoreCase)) return trimmed;
            if (trimmed.EndsWith(":", StringComparison.Ordinal)) trimmed += "\\";
            return Path.Combine(trimmed, "KungFuWhale");
        }

        private void BrowseLocation()
        {
            using (FolderBrowserDialog dialog = new FolderBrowserDialog())
            {
                dialog.Description = I18n.T("location.browseHint");
                dialog.ShowNewFolderButton = true;
                try
                {
                    string current = Path.GetFullPath(_locationBox.Text.Trim());
                    DirectoryInfo info = new DirectoryInfo(current);
                    if (string.Equals(info.Name, "KungFuWhale", StringComparison.OrdinalIgnoreCase) && info.Parent != null)
                        dialog.SelectedPath = info.Parent.FullName;
                    else if (Directory.Exists(current))
                        dialog.SelectedPath = current;
                }
                catch { }
                if (dialog.ShowDialog(this) == DialogResult.OK)
                    _locationBox.Text = WithInstallFolder(dialog.SelectedPath);
            }
        }

        private string ValidateLocation()
        {
            if (!SecurityUtil.IsElevated()) return I18n.T("error.admin");
            string dir = _locationBox.Text.Trim().Trim('"');
            if (dir.Length == 0) return I18n.T("location.empty");

            string full;
            try { full = Path.GetFullPath(dir); }
            catch { return I18n.T("location.empty"); }

            string root = Path.GetPathRoot(full);
            if (string.IsNullOrEmpty(root) || full.TrimEnd('\\').Equals(root.TrimEnd('\\'), StringComparison.OrdinalIgnoreCase))
            {
                // A bare drive such as D:\ means "create KungFuWhale here", matching Browse.
                full = Path.Combine(full, "KungFuWhale");
                _locationBox.Text = full;
            }

            string[] blocked = new string[]
            {
                Environment.GetFolderPath(Environment.SpecialFolder.Windows),
                Environment.GetFolderPath(Environment.SpecialFolder.System)
            };
            foreach (string item in blocked)
            {
                if (string.IsNullOrEmpty(item)) continue;
                string prefix = item.TrimEnd('\\');
                if (full.StartsWith(prefix + "\\", StringComparison.OrdinalIgnoreCase) ||
                    full.Equals(prefix, StringComparison.OrdinalIgnoreCase))
                    return I18n.T("location.invalid");
            }

            try
            {
                Directory.CreateDirectory(full);
                string probe = Path.Combine(full, "kfw-write-" + Guid.NewGuid().ToString("N") + ".tmp");
                using (FileStream stream = new FileStream(probe, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    stream.WriteByte(0x41);
                    stream.Flush(true);
                }
                File.Delete(probe);
            }
            catch (Exception ex)
            {
                return I18n.F("location.denied", ex.Message);
            }

            try
            {
                DriveInfo drive = new DriveInfo(Path.GetPathRoot(full));
                if (drive.AvailableFreeSpace < 300L * 1024 * 1024)
                    return I18n.T("location.space");
            }
            catch { }

            _options.Dir = full;
            return null;
        }

        private void StartInstall()
        {
            _options.Dir = _locationBox.Text.Trim().Trim('"');
            _options.Desktop = _desktopBox.Checked;
            _options.StartMenu = _startMenuBox.Checked;
            _options.Key = _keyBox.Text.Trim();
            _options.Mirror = _mirrorBox.SelectedIndex == 1 ? "tsinghua" : (_mirrorBox.SelectedIndex == 2 ? "aliyun" : "pypi");

            _installing = true;
            _installFailed = false;
            ResetProgress();
            ShowPage(5);

            _engine = new InstallEngine(_options, _log, OnEngineProgress);
            _installThread = new Thread(delegate()
            {
                string error = _engine.Run();
                try
                {
                    BeginInvoke(new Action(delegate() { OnInstallComplete(error); }));
                }
                catch { }
            });
            _installThread.IsBackground = true;
            _installThread.Name = "KungFuWhaleInstall";
            _installThread.Start();
            UpdateNavigation();
        }

        private void ResetProgress()
        {
            _bar.Value = 0;
            _detailsBox.Text = "";
            _detailsCheck.Checked = false;
            _detailsBox.Visible = false;
            _progressError.Visible = false;
            _progressError.Text = "";
            for (int i = 0; i < _stepLabels.Length; i++) SetStepState(i, 0);
        }

        private void SetStepState(int index, int state)
        {
            if (index < 0 || index >= _stepLabels.Length) return;
            string key = _stepKeys[index];
            string text = I18n.T("step." + key);
            string prefix;
            Color color;
            FontStyle style = FontStyle.Regular;
            if (state == 2) { prefix = "âœ“  "; color = Theme.Accent; }
            else if (state == 1) { prefix = "â—  "; color = Theme.Ink; style = FontStyle.Bold; }
            else { prefix = "â—‹  "; color = Theme.Muted; }
            _stepLabels[index].Text = prefix + text;
            _stepLabels[index].ForeColor = color;
            _stepLabels[index].Font = Theme.Font(9.2F, style);
        }

        private void OnEngineProgress(int percent, string step, string detail)
        {
            try
            {
                if (IsHandleCreated && !IsDisposed)
                    BeginInvoke(new Action(delegate() { ApplyProgress(percent, step, detail); }));
            }
            catch { }
        }

        private void ApplyProgress(int percent, string step, string detail)
        {
            _bar.Value = Math.Max(_bar.Value, percent);
            int current = Array.IndexOf(_stepKeys, step);
            if (current >= 0)
            {
                for (int i = 0; i < current; i++) SetStepState(i, 2);
                SetStepState(current, 1);
            }
            if (!string.IsNullOrEmpty(detail))
            {
                string line = detail.Trim();
                if (line.Length > 300) line = line.Substring(0, 300) + "â€¦";
                if (_detailsBox.Text.Length > 60000) _detailsBox.Text = _detailsBox.Text.Substring(_detailsBox.Text.Length - 40000);
                _detailsBox.AppendText(line + "\r\n");
            }
        }

        private void OnInstallComplete(string error)
        {
            _installing = false;
            if (string.IsNullOrEmpty(error))
            {
                _bar.Value = 100;
                for (int i = 0; i < _stepLabels.Length; i++) SetStepState(i, 2);
                ShowPage(6);
                _log.Write("UI: installation completed.");
            }
            else
            {
                _installFailed = true;
                string summary = error;
                int newline = summary.IndexOf('\n');
                if (newline > 0) summary = summary.Substring(0, newline);
                if (summary.Length > 180) summary = summary.Substring(0, 180) + "â€¦";
                _progressError.Text = summary + "\r\n" + I18n.F("error.logpath", _log.Path);
                _progressError.Visible = true;
                _detailsCheck.Checked = true;
                _detailsBox.Visible = true;
                _log.Write("UI: installation failed: " + error);
                UpdateNavigation();
            }
        }

        private static string LoadLicense()
        {
            try
            {
                using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("LICENSE"))
                {
                    if (stream != null)
                    {
                        using (StreamReader reader = new StreamReader(stream, Encoding.UTF8))
                            return reader.ReadToEnd();
                    }
                }
            }
            catch { }
            return "Apache License 2.0";
        }
    }

    internal sealed class UninstallForm : Form
    {
        private readonly SetupOptions _options;
        private readonly SetupLog _log;
        private readonly List<Panel> _pages = new List<Panel>();
        private readonly UninstallEngine _engine;

        private BrandBanner _banner;
        private Panel _content;
        private Label _errorLabel;
        private Button _action;
        private Button _cancel;
        private int _index;
        private bool _running;

        private CheckBox _keepData;
        private Label _keepPath;
        private ProgressBarEx _bar;
        private Label _status;
        private TextBox _details;
        private Label _doneText;

        public int ExitCode { get; set; }

        public UninstallForm(SetupOptions options, SetupLog log)
        {
            _options = options;
            _log = log;
            _engine = new UninstallEngine(options, log, OnEngineProgress);

            Text = I18n.T("uninstall.title");
            ClientSize = new Size(700, 480);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Theme.Surface;
            Font = Theme.Font(9F);
            AutoScaleMode = AutoScaleMode.Dpi;
            try { Icon = IconUtil.GetAppIcon(); } catch { }

            _banner = new BrandBanner();
            _banner.Dock = DockStyle.Top;
            _banner.ShowVersion = false;
            _banner.Subtitle = I18n.T("uninstall.heading");
            Controls.Add(_banner);

            Panel footer = new Panel();
            footer.Dock = DockStyle.Bottom;
            footer.Height = 68;
            footer.BackColor = Theme.Footer;
            footer.Paint += delegate(object sender, PaintEventArgs e)
            {
                using (Pen pen = new Pen(Theme.Border)) e.Graphics.DrawLine(pen, 0, 0, footer.Width, 0);
            };
            Controls.Add(footer);

            _content = new Panel();
            _content.Dock = DockStyle.Fill;
            _content.BackColor = Theme.Surface;
            _content.Padding = new Padding(30, 22, 30, 8);
            Controls.Add(_content);
            _content.BringToFront();

            _errorLabel = new Label();
            _errorLabel.AutoSize = false;
            _errorLabel.AutoEllipsis = true;
            _errorLabel.ForeColor = Theme.Danger;
            _errorLabel.Font = Theme.Font(8.7F);
            _errorLabel.Location = new Point(30, 38);
            _errorLabel.Size = new Size(360, 20);
            _errorLabel.Visible = false;
            footer.Controls.Add(_errorLabel);

            _cancel = MakeButton(I18n.T("nav.cancel"), Theme.Footer, Theme.Muted, false, false);
            _cancel.Size = new Size(96, 32);
            _cancel.Location = new Point(572, 18);
            _cancel.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            _cancel.Click += delegate { if (!_running) Close(); };
            footer.Controls.Add(_cancel);

            _action = MakeButton(I18n.T("uninstall.button"), Theme.Danger, Color.White, true, true);
            _action.Size = new Size(112, 34);
            _action.Location = new Point(450, 17);
            _action.Anchor = AnchorStyles.Top | AnchorStyles.Right;
            _action.Click += delegate { ActionClicked(); };
            footer.Controls.Add(_action);

            BuildPages();
            ShowPage(0);
        }

        private static Button MakeButton(string text, Color background, Color foreground, bool flatBorder, bool bold)
        {
            Button button = new Button();
            button.Text = text;
            button.FlatStyle = FlatStyle.Flat;
            button.FlatAppearance.BorderSize = flatBorder ? 0 : 1;
            button.FlatAppearance.BorderColor = Theme.Border;
            button.BackColor = background;
            button.ForeColor = foreground;
            button.Font = Theme.Font(9F, bold ? FontStyle.Bold : FontStyle.Regular);
            button.Cursor = Cursors.Hand;
            button.UseVisualStyleBackColor = false;
            return button;
        }

        private void BuildPages()
        {
            // 0: confirm
            Panel confirm = new Panel();
            confirm.Dock = DockStyle.Fill;
            confirm.BackColor = Theme.Surface;
            Label title = new Label();
            title.Text = I18n.T("uninstall.heading");
            title.Font = Theme.Font(15.5F, FontStyle.Bold);
            title.ForeColor = Theme.Ink;
            title.AutoSize = true;
            confirm.Controls.Add(title);

            Label body = new Label();
            body.Text = I18n.T("uninstall.body");
            body.Font = Theme.Font(9.3F);
            body.ForeColor = Theme.Muted;
            body.AutoSize = true;
            body.MaximumSize = new Size(620, 0);
            body.Location = new Point(0, 48);
            confirm.Controls.Add(body);

            _keepData = new MonoCheckBox();
            _keepData.Text = I18n.T("uninstall.keep");
            _keepData.Checked = true;
            _keepData.AutoSize = true;
            _keepData.Font = Theme.Font(9.2F);
            _keepData.Location = new Point(0, 150);
            _keepData.CheckedChanged += delegate { _keepPath.Visible = _keepData.Checked; };
            confirm.Controls.Add(_keepData);

            _keepPath = new Label();
            _keepPath.Text = I18n.F("uninstall.keepnote", _engine.Target);
            _keepPath.Font = Theme.Font(8.4F);
            _keepPath.ForeColor = Theme.Muted;
            _keepPath.AutoSize = true;
            _keepPath.MaximumSize = new Size(620, 0);
            _keepPath.Location = new Point(20, 178);
            confirm.Controls.Add(_keepPath);
            _pages.Add(confirm);

            // 1: progress
            Panel progress = new Panel();
            progress.Dock = DockStyle.Fill;
            progress.BackColor = Theme.Surface;
            Label progressTitle = new Label();
            progressTitle.Text = I18n.T("uninstall.progress");
            progressTitle.Font = Theme.Font(15.5F, FontStyle.Bold);
            progressTitle.ForeColor = Theme.Ink;
            progressTitle.AutoSize = true;
            progress.Controls.Add(progressTitle);

            _status = new Label();
            _status.Text = I18n.T("uninstall.stopping");
            _status.Font = Theme.Font(9.3F);
            _status.ForeColor = Theme.Muted;
            _status.AutoSize = true;
            _status.Location = new Point(0, 50);
            progress.Controls.Add(_status);

            _bar = new ProgressBarEx();
            _bar.Location = new Point(0, 86);
            _bar.Size = new Size(640, 10);
            progress.Controls.Add(_bar);

            _details = new TextBox();
            _details.Multiline = true;
            _details.ReadOnly = true;
            _details.ScrollBars = ScrollBars.Vertical;
            _details.BackColor = Color.FromArgb(248, 250, 251);
            _details.Font = new Font("Consolas", 7.8F);
            _details.Location = new Point(0, 116);
            _details.Size = new Size(640, 96);
            progress.Controls.Add(_details);
            _pages.Add(progress);

            // 2: done
            Panel done = new Panel();
            done.Dock = DockStyle.Fill;
            done.BackColor = Theme.Surface;
            CheckBadge badge = new CheckBadge();
            badge.Location = new Point(0, 4);
            done.Controls.Add(badge);

            Label doneTitle = new Label();
            doneTitle.Text = I18n.T("finish.title");
            doneTitle.Font = Theme.Font(17F, FontStyle.Bold);
            doneTitle.ForeColor = Theme.Ink;
            doneTitle.AutoSize = true;
            doneTitle.Location = new Point(82, 8);
            done.Controls.Add(doneTitle);

            _doneText = new Label();
            _doneText.Font = Theme.Font(9.2F);
            _doneText.ForeColor = Theme.Muted;
            _doneText.AutoSize = true;
            _doneText.MaximumSize = new Size(600, 0);
            _doneText.Location = new Point(82, 54);
            done.Controls.Add(_doneText);
            _pages.Add(done);

            _content.Controls.Add(confirm);
            _content.Controls.Add(progress);
            _content.Controls.Add(done);
            progress.Visible = false;
            done.Visible = false;
        }

        private void ShowPage(int index)
        {
            for (int i = 0; i < _pages.Count; i++) _pages[i].Visible = i == index;
            _index = index;
            _errorLabel.Visible = false;
            if (index == 0)
            {
                _action.Visible = true;
                _action.Text = I18n.T("uninstall.button");
                _action.BackColor = Theme.Danger;
                _action.Enabled = true;
                _cancel.Visible = true;
                _cancel.Enabled = true;
            }
            else if (index == 1)
            {
                _action.Visible = false;
                _cancel.Visible = false;
            }
            else
            {
                _action.Visible = true;
                _action.Text = I18n.T("nav.close");
                _action.BackColor = Theme.Accent;
                _action.Enabled = true;
                _cancel.Visible = false;
            }
        }

        private void ActionClicked()
        {
            if (_index == 2) { Close(); return; }
            if (_index != 0 || _running) return;
            _options.KeepData = _keepData.Checked;
            _options.Dir = _engine.Target;
            StartUninstall();
        }

        private void StartUninstall()
        {
            _running = true;
            _bar.Value = 0;
            _details.Text = "";
            ShowPage(1);

            Thread worker = new Thread(delegate()
            {
                string error = _engine.Run();
                try
                {
                    BeginInvoke(new Action(delegate() { OnUninstallComplete(error); }));
                }
                catch { }
            });
            worker.IsBackground = true;
            worker.Name = "KungFuWhaleUninstall";
            worker.Start();
        }

        private void OnEngineProgress(int percent, string step, string detail)
        {
            try
            {
                if (IsHandleCreated && !IsDisposed)
                    BeginInvoke(new Action(delegate() { ApplyProgress(percent, step, detail); }));
            }
            catch { }
        }

        private void ApplyProgress(int percent, string step, string detail)
        {
            _bar.Value = Math.Max(_bar.Value, percent);
            if (step == "stop") _status.Text = I18n.T("uninstall.stopping");
            else if (step == "shortcuts") _status.Text = I18n.T("uninstall.shortcuts");
            else if (step == "registry") _status.Text = I18n.T("uninstall.registry");
            else if (step == "files") _status.Text = I18n.T("uninstall.files");
            else if (step == "finish") _status.Text = I18n.T("uninstall.progress");
            if (!string.IsNullOrEmpty(detail)) _details.AppendText(detail + "\r\n");
        }

        private void OnUninstallComplete(string error)
        {
            _running = false;
            if (string.IsNullOrEmpty(error))
            {
                ShowPage(2);
                _doneText.Text = _options.KeepData
                    ? I18n.F("uninstall.done.keep", _engine.Target)
                    : I18n.T("uninstall.done");
            }
            else
            {
                _status.Text = I18n.F("uninstall.failed", error);
                _status.ForeColor = Theme.Danger;
                _action.Visible = true;
                _action.Text = I18n.T("nav.close");
                _action.BackColor = Theme.Accent;
                _action.Enabled = true;
                _cancel.Visible = false;
            }
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (_running)
            {
                e.Cancel = true;
                MessageBox.Show(I18n.T("progress.working"), I18n.T("uninstall.title"), MessageBoxButtons.OK, MessageBoxIcon.Information);
                return;
            }
            base.OnFormClosing(e);
        }
    }
}
