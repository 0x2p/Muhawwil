using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("مُحوّل")]
[assembly: AssemblyDescription("مُحوّل")]
[assembly: AssemblyCompany("مُحوّل")]
[assembly: AssemblyProduct("مُحوّل")]
[assembly: AssemblyVersion("1.1.0.0")]
[assembly: AssemblyFileVersion("1.1.0.0")]

internal static class MuhawwilLauncher
{
    [STAThread]
    private static int Main(string[] args)
    {
        if (Array.IndexOf(args, "--setup-check") >= 0)
        {
            Mutex resident;
            if (!Mutex.TryOpenExisting(@"Local\Muhawwil.DesktopWheel.BackgroundV2", out resident))
                return 0;
            using (resident)
                return 2;
        }
        bool background = Array.IndexOf(args, "--background") >= 0;
        string root = AppDomain.CurrentDomain.BaseDirectory;
        try
        {
            string runtime = FindRuntime(root);
            string script = Path.Combine(root, "desktop.py");
            if (runtime == null || !File.Exists(script))
                throw new FileNotFoundException("Muhawwil runtime or desktop.py is missing.");
            ProcessStartInfo start = new ProcessStartInfo();
            start.FileName = runtime;
            start.Arguments = "\"" + script + "\"" + (background ? " --background" : "");
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            using (Process process = Process.Start(start))
            {
                if (process == null) throw new InvalidOperationException("Unable to start Muhawwil.");
            }
            return 0;
        }
        catch (Exception error)
        {
            try
            {
                string folder = Path.Combine(root, ".runtime");
                Directory.CreateDirectory(folder);
                File.WriteAllText(Path.Combine(folder, "launcher-error.txt"), error.Message);
            }
            catch { }
            if (!background)
                MessageBox.Show("تعذّر تشغيل مُحوّل. تأكد من وجود ملفات البرنامج وPython.", "مُحوّل", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }

    private static string FindRuntime(string root)
    {
        string saved = Path.Combine(root, ".runtime", "python-path.txt");
        string[] candidates = {
            Path.Combine(root, ".venv", "Scripts", "pythonw.exe"),
            Path.Combine(root, "runtime", "python", "pythonw.exe"),
            File.Exists(saved) ? File.ReadAllText(saved).Trim() : "",
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "python", "pythonw.exe")
        };
        foreach (string path in candidates)
            if (!String.IsNullOrWhiteSpace(path) && Path.IsPathRooted(path) && File.Exists(path)) return path;
        return null;
    }
}
