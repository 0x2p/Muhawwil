using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;
using Timer = System.Windows.Forms.Timer;

[assembly: AssemblyTitle("مثبّت مُحوّل")]
[assembly: AssemblyProduct("مُحوّل")]
[assembly: AssemblyDescription("مثبّت مُحوّل لنظام Windows")]
[assembly: AssemblyFileVersion("1.1.0.0")]

internal sealed class SetupWindow : Form
{
    private static readonly Color Surface = Color.FromArgb(16, 16, 18);
    private static readonly Color Line = Color.FromArgb(39, 39, 43);
    private static readonly Color Ink = Color.FromArgb(246, 245, 248);
    private static readonly Color Muted = Color.FromArgb(197, 193, 203);
    private static readonly Color Accent = Color.FromArgb(168, 138, 250);
    private readonly Button language = new Button(), primary = new Button(), back = new Button();
    private readonly Label eyebrow = new Label(), heading = new Label(), detail = new Label();
    private readonly Label progressLabel = new Label(), amount = new Label();
    private readonly PictureBox brand = new PictureBox();
    private readonly Timer timer = new Timer { Interval = 16 };
    private readonly Stopwatch clock = Stopwatch.StartNew();
    private bool arabic = true;
    private int stage, target, errorCode;
    private double shown, progressFrom;
    private long transitionAt = -1000, progressAt, lastRead;
    private string progressFile;
    private bool animate = SystemInformation.IsMenuAnimationEnabled;

    [DllImport("dwmapi.dll")]
    private static extern int DwmSetWindowAttribute(IntPtr window, int attribute, ref int value, int size);

    [STAThread]
    private static void Main()
    {
        bool first;
        using (var instance = new Mutex(true, @"Local\Muhawwil.Setup", out first))
        {
            if (!first) return;
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupWindow());
        }
    }

    private SetupWindow()
    {
        Text = "مُحوّل";
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        ClientSize = new Size(600, 346);
        FormBorderStyle = FormBorderStyle.FixedSingle;
        MaximizeBox = false;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleMode = AutoScaleMode.None;
        BackColor = Surface;
        ForeColor = Ink;
        DoubleBuffered = true;
        Font = new Font("Segoe UI", 10f);
        using (var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream("Brand.png"))
        using (var image = Image.FromStream(stream))
            brand.Image = new Bitmap(image);
        brand.SizeMode = PictureBoxSizeMode.Zoom;
        brand.AccessibleName = "مُحوّل";
        brand.Bounds = new Rectangle(482, 13, 94, 36);
        brand.BackColor = Color.FromArgb(18, 18, 20);
        Controls.Add(brand);

        AddButton(language, new Rectangle(21, 12, 42, 38), Color.FromArgb(27, 27, 30), Ink, Color.FromArgb(54, 54, 58));
        AddButton(primary, new Rectangle(21, 295, 122, 38), Accent, Color.FromArgb(25, 16, 37), Color.FromArgb(192, 169, 255));
        AddButton(back, new Rectangle(494, 295, 84, 38), Color.FromArgb(20, 20, 23), Ink, Color.FromArgb(20, 20, 23));
        primary.TabIndex = 0;
        back.TabIndex = 1;
        language.TabIndex = 2;
        AddLabel(eyebrow, 12, false);
        AddLabel(heading, 29, true);
        AddLabel(detail, 15, false);
        AddLabel(progressLabel, 12, false);
        AddLabel(amount, 12, false);
        language.Click += delegate { arabic = !arabic; Render(true); };
        back.Click += delegate { stage = stage == 4 ? 1 : 0; Render(true); primary.Focus(); };
        primary.Click += async delegate
        {
            if (stage == 0) { stage = 1; Render(true); }
            else if (stage == 1 || stage == 4) await Install();
            else if (stage == 3) Close();
        };
        AcceptButton = primary;
        FormClosing += delegate(object sender, FormClosingEventArgs e) { if (stage == 2 && e.CloseReason == CloseReason.UserClosing) e.Cancel = true; };
        timer.Tick += delegate { Frame(); };
        timer.Start();
        Render(false);
    }

    protected override void OnHandleCreated(EventArgs e)
    {
        base.OnHandleCreated(e);
        int dark = 1;
        if (DwmSetWindowAttribute(Handle, 20, ref dark, 4) != 0)
            DwmSetWindowAttribute(Handle, 19, ref dark, 4);
    }

    private void AddButton(Button button, Rectangle bounds, Color fill, Color text, Color border)
    {
        button.Bounds = bounds;
        button.FlatStyle = FlatStyle.Flat;
        button.FlatAppearance.BorderColor = border;
        button.FlatAppearance.MouseOverBackColor = Color.FromArgb(
            Math.Min(255, fill.R + 18), Math.Min(255, fill.G + 18), Math.Min(255, fill.B + 18));
        button.FlatAppearance.MouseDownBackColor = fill;
        button.BackColor = fill;
        button.ForeColor = text;
        button.UseVisualStyleBackColor = false;
        using (var shape = RoundRect(new RectangleF(0, 0, bounds.Width, bounds.Height), 8))
            button.Region = new Region(shape);
        Controls.Add(button);
    }

    private void AddLabel(Label label, int size, bool bold)
    {
        label.Font = new Font("Segoe UI", size, bold ? FontStyle.Bold : FontStyle.Regular, GraphicsUnit.Pixel);
        label.UseMnemonic = false;
        label.BackColor = Color.Transparent;
        Controls.Add(label);
    }

    private static readonly string[] TitlesAr = { "جاهز للتثبيت", "تثبيت مُحوّل", "جارٍ التثبيت", "اكتمل التثبيت", "تعذّر التثبيت" };
    private static readonly string[] TitlesEn = { "Ready to set up", "Install مُحوّل", "Installing", "Installation complete", "Installation failed" };
    private static readonly string[] DetailAr = {
        "بنثبّت مُحوّل ونضيفه إلى قائمة ابدأ.", "بيُثبّت مُحوّل لحسابك في Windows.",
        "نجهّز مُحوّل للاستخدام.", "تقدر تفتح مُحوّل من قائمة ابدأ."
    };
    private static readonly string[] DetailEn = {
        "Setup will install مُحوّل and add it to the Start menu.", "مُحوّل will be installed for your Windows account.",
        "Getting مُحوّل ready to use.", "You can open مُحوّل from the Start menu."
    };
    private static readonly string[] ActionAr = { "التالي   ←", "متابعة   ←", "جارٍ التثبيت…", "إنهاء   ✓", "حاول مرة ثانية" };
    private static readonly string[] ActionEn = { "Next   →", "Continue   →", "Installing…", "Finish   ✓", "Retry" };

    private string ErrorMessage()
    {
        switch (errorCode)
        {
            case 10: return arabic ? "يتطلب مُحوّل Windows 10 أو 11 بمعمارية 64 بت." : "مُحوّل requires 64-bit Windows 10 or 11.";
            case 11: return arabic ? "أغلق مُحوّل من أيقونته بجانب الساعة ثم حاول مرة ثانية." : "Close مُحوّل from the icon by the clock, then retry.";
            case 12: return arabic ? "تعذّر تثبيت WebView2. تأكد من اتصالك بالإنترنت وحاول مرة ثانية." : "WebView2 could not be installed. Check your internet connection and retry.";
            default: return arabic ? "تعذّر تثبيت ملفات مُحوّل. حاول مرة ثانية." : "Setup couldn't install the مُحوّل files. Try again.";
        }
    }

    private void Render(bool motion)
    {
        eyebrow.Text = arabic ? "مثبّت \u200eWindows\u200f   ·   \u200e1.1.0" : "Windows installer   ·   1.1.0";
        heading.Text = (arabic ? TitlesAr : TitlesEn)[stage];
        detail.Text = stage == 4 ? ErrorMessage() : (arabic ? DetailAr : DetailEn)[stage];
        language.Text = arabic ? "E" : "ع";
        language.AccessibleName = arabic ? "Switch to English" : "التبديل إلى العربية";
        primary.Text = (arabic ? ActionAr : ActionEn)[stage];
        primary.Enabled = stage != 2;
        back.Text = arabic ? "رجوع" : "Back";
        back.Visible = stage == 1 || stage == 4;
        progressLabel.Visible = amount.Visible = stage == 2;
        foreach (var label in new[] { eyebrow, heading, detail, progressLabel, amount })
        {
            label.RightToLeft = arabic ? RightToLeft.Yes : RightToLeft.No;
            // WinForms mirrors TextAlign automatically for a right-to-left label.
            label.TextAlign = ContentAlignment.MiddleLeft;
        }
        transitionAt = motion && animate ? clock.ElapsedMilliseconds : -1000;
        LayoutStage(clock.ElapsedMilliseconds);
        UpdateProgress();
        Invalidate();
    }

    private void LayoutStage(long now)
    {
        double ease = Ease((now - transitionAt) / 230d);
        int top = (stage == 2 ? 92 : 111) + (int)Math.Round(7 * (1 - ease));
        int left = arabic ? 178 : 24;
        eyebrow.Bounds = new Rectangle(left, top, 398, 22);
        heading.Bounds = new Rectangle(left, top + 26, 398, 47);
        detail.Bounds = new Rectangle(left, top + 76, 398, 45);
        eyebrow.ForeColor = Blend(Surface, Color.FromArgb(182, 162, 237), .25 + .75 * ease);
        heading.ForeColor = Blend(Surface, Ink, .25 + .75 * ease);
        detail.ForeColor = Blend(Surface, Muted, .25 + .75 * ease);
        progressLabel.Bounds = new Rectangle(arabic ? 235 : 24, 238, 341, 25);
        progressLabel.ForeColor = Muted;
        amount.Bounds = new Rectangle(arabic ? 178 : 381, 238, 42, 25);
        amount.ForeColor = Ink;
        amount.RightToLeft = RightToLeft.No;
        amount.TextAlign = arabic ? ContentAlignment.MiddleLeft : ContentAlignment.MiddleRight;
    }

    private void Frame()
    {
        long now = clock.ElapsedMilliseconds;
        if (now - transitionAt <= 250) LayoutStage(now);
        if (stage != 2) return;
        if (progressFile != null && now - lastRead >= 60)
        {
            lastRead = now;
            try
            {
                if (File.Exists(progressFile))
                {
                    foreach (string line in File.ReadAllLines(progressFile))
                    {
                        int value;
                        if (line.StartsWith("Progress=", StringComparison.Ordinal) &&
                            int.TryParse(line.Substring(9), out value))
                            SetProgress(Math.Min(99, value));
                    }
                }
            }
            catch (IOException) { } // The installer can be writing the same file.
            catch (UnauthorizedAccessException) { }
        }
        double valueNow = animate ? progressFrom + (target - progressFrom) * Ease((now - progressAt) / 190d) : target;
        if (Math.Abs(valueNow - shown) > .01)
        {
            shown = valueNow;
            Invalidate(new Rectangle(arabic ? 178 : 24, 225, 398, 8));
        }
    }

    private void SetProgress(int value)
    {
        if (value <= target) return;
        progressFrom = shown;
        target = value;
        progressAt = clock.ElapsedMilliseconds;
        UpdateProgress();
    }

    private void UpdateProgress()
    {
        amount.Text = target + "%";
        progressLabel.Text = target < 15 ? (arabic ? "جارٍ تجهيز الملفات…" : "Preparing files…")
            : target < 97 ? (arabic ? "جارٍ نسخ ملفات البرنامج…" : "Copying application files…")
            : (arabic ? "جارٍ إنهاء التثبيت…" : "Finishing setup…");
    }

    private async Task Install()
    {
        target = 0;
        shown = progressFrom = 0;
        stage = 2;
        Render(true);
        string folder = Path.Combine(Path.GetTempPath(), "MuhawwilSetup-" + Guid.NewGuid().ToString("N"));
        progressFile = Path.Combine(folder, "install-progress.ini");
        try
        {
            errorCode = await Task.Run(() => RunBackend(folder));
            if (errorCode == 0)
            {
                SetProgress(100);
                if (animate) await Task.Delay(190);
                stage = 3;
            }
            else stage = 4;
        }
        catch (Exception)
        {
            errorCode = 1;
            stage = 4;
        }
        finally
        {
            progressFile = null;
            try { if (Directory.Exists(folder)) Directory.Delete(folder, true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        Render(true);
        primary.Focus();
    }

    private static int RunBackend(string folder)
    {
        if (!Environment.Is64BitOperatingSystem) return 10;
        Directory.CreateDirectory(folder);
        string child = Path.Combine(folder, "Install.exe");
        using (var source = File.OpenRead(Application.ExecutablePath))
        {
            var footer = new byte[16];
            source.Seek(-footer.Length, SeekOrigin.End);
            if (source.Read(footer, 0, footer.Length) != footer.Length ||
                System.Text.Encoding.ASCII.GetString(footer, 8, 8) != "MUHSETUP")
                throw new InvalidDataException("Setup payload is unavailable.");
            long bytes = BitConverter.ToInt64(footer, 0);
            if (bytes <= 0 || bytes >= source.Length - footer.Length)
                throw new InvalidDataException("Setup payload has an invalid length.");
            source.Seek(-bytes - footer.Length, SeekOrigin.End);
            using (var destination = new FileStream(child, FileMode.CreateNew))
            {
                byte[] buffer = new byte[1024 * 1024];
                while (bytes > 0)
                {
                    int count = source.Read(buffer, 0, (int)Math.Min(bytes, buffer.Length));
                    if (count == 0) throw new EndOfStreamException();
                    destination.Write(buffer, 0, count);
                    bytes -= count;
                }
            }
        }
        using (var process = Process.Start(new ProcessStartInfo(child, "/S /FRONTEND")
        {
            UseShellExecute = false,
            CreateNoWindow = true,
            WorkingDirectory = folder
        }))
        {
            process.WaitForExit();
            return process.ExitCode;
        }
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        using (var header = new SolidBrush(Color.FromArgb(18, 18, 20)))
        using (var footer = new SolidBrush(Color.FromArgb(20, 20, 23)))
        using (var border = new Pen(Line))
        {
            g.FillRectangle(header, 0, 0, 600, 63);
            g.FillRectangle(footer, 0, 282, 600, 64);
            g.DrawLine(border, 0, 62, 600, 62);
            g.DrawLine(border, 0, 281, 600, 281);
        }
        DrawTiles(g);
        if (stage != 2) return;
        int start = arabic ? 178 : 24;
        using (var path = RoundRect(new RectangleF(start, 226, 398, 6), 3))
        using (var track = new SolidBrush(Color.FromArgb(48, 40, 61)))
        {
            g.FillPath(track, path);
            float width = (float)(398 * shown / 100);
            if (width <= .1f) return;
            var state = g.Save();
            g.SetClip(path);
            var fill = new RectangleF(arabic ? start + 398 - width : start, 226, width, 6);
            using (var brush = new LinearGradientBrush(fill, Color.FromArgb(128, 96, 219), Color.FromArgb(188, 158, 255), arabic ? 180 : 0))
                g.FillRectangle(brush, fill);
            g.Restore(state);
        }
    }

    private void DrawTiles(Graphics g)
    {
        var state = g.Save();
        g.SetClip(new Rectangle(0, 63, 600, 218));
        g.TranslateTransform(arabic ? -43 : 431, arabic ? 197 : 153);
        g.RotateTransform(arabic ? -15 : 15);
        string[] formats = { "PDF", "PNG", "JPG", "WEBP", "ZIP", "MP4" };
        using (var font = new Font("Segoe UI", 11, GraphicsUnit.Pixel))
        using (var alignment = new StringFormat { Alignment = StringAlignment.Center, LineAlignment = StringAlignment.Center })
        {
            for (int i = 0; i < formats.Length; i++)
            {
                int column = i % 3;
                int level = arabic ? 3 - column : column + 1;
                var rectangle = new RectangleF(column * 76, i / 3 * 75, 68, 68);
                using (var shape = RoundRect(rectangle, 9))
                using (var fill = new SolidBrush(Blend(Surface, Color.FromArgb(43, 34, 61), level * .15)))
                using (var border = new Pen(Blend(Surface, Color.FromArgb(73, 56, 103), level * .17)))
                using (var ink = new SolidBrush(Blend(Surface, Color.FromArgb(158, 137, 219), level * .15)))
                {
                    g.FillPath(fill, shape);
                    g.DrawPath(border, shape);
                    g.DrawString(formats[i], font, ink, rectangle, alignment);
                }
            }
        }
        g.Restore(state);
    }

    private static GraphicsPath RoundRect(RectangleF box, float radius)
    {
        float d = radius * 2;
        var path = new GraphicsPath();
        path.AddArc(box.Left, box.Top, d, d, 180, 90);
        path.AddArc(box.Right - d, box.Top, d, d, 270, 90);
        path.AddArc(box.Right - d, box.Bottom - d, d, d, 0, 90);
        path.AddArc(box.Left, box.Bottom - d, d, d, 90, 90);
        path.CloseFigure();
        return path;
    }

    private static double Ease(double t) { return 1 - Math.Pow(1 - Math.Min(1, Math.Max(0, t)), 3); }
    private static Color Blend(Color a, Color b, double t)
    {
        return Color.FromArgb((int)(a.R + (b.R - a.R) * t), (int)(a.G + (b.G - a.G) * t), (int)(a.B + (b.B - a.B) * t));
    }
}
