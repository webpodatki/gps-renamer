using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class Setup
{
    private const string AppFolder = "GPS Renamer 11.0";
    private const string AppExe = "GPS_Renamer_11.0.exe";
    private const string UninstallExe = "Odinstaluj.exe";
    private const string RegistryKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\GPSRenamer.11.0";

    private static readonly string[] ShortcutNames = { "Menu Start", "Pulpit", "Autostart" };

    [STAThread]
    private static int Main(string[] args)
    {
        bool preview = args.Length == 2 && args[0] == "--preview-wizard";
        string previewRoot = preview ? Path.GetFullPath(args[1]) : null;
        if (preview && !Directory.Exists(previewRoot)) return 2;

        var principal = new System.Security.Principal.WindowsPrincipal(System.Security.Principal.WindowsIdentity.GetCurrent());
        if (!preview && !principal.IsInRole(System.Security.Principal.WindowsBuiltInRole.Administrator)) {
            try {
                Process.Start(new ProcessStartInfo(Application.ExecutablePath) { Verb = "runas", UseShellExecute = true });
                return 0;
            } catch (System.ComponentModel.Win32Exception) { return 1; }
        }

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var form = new Form {
            Text = "Instalacja — GPS Renamer (wersja 11.0)",
            ClientSize = new Size(620, 420), StartPosition = FormStartPosition.CenterScreen,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false,
            Font = SystemFonts.MessageBoxFont
        };
        var header = new Panel { Dock = DockStyle.Top, Height = 82, BackColor = Color.White };
        var title = new Label { Location = new Point(24, 16), Size = new Size(555, 22),
            Font = new Font(form.Font, FontStyle.Bold) };
        var subtitle = new Label { Location = new Point(38, 42), Size = new Size(548, 28) };
        header.Controls.AddRange(new Control[] { title, subtitle });

        var body = new Panel { Dock = DockStyle.Fill };
        var folderPage = new Panel { Dock = DockStyle.Fill };
        var taskPage = new Panel { Dock = DockStyle.Fill };
        var finalPage = new Panel { Dock = DockStyle.Fill };
        var intro = new Label { Location = new Point(40, 22), Size = new Size(535, 42),
            Text = "Wybierz folder nadrzędny. Instalator utworzy w nim folder GPS Renamer 11.0." };
        var location = new TextBox { Location = new Point(40, 77), Width = 417,
            Text = preview ? previewRoot : Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles) };
        var browse = new Button { Text = "Przeglądaj…", Location = new Point(465, 75), Size = new Size(113, 27) };
        browse.Click += delegate {
            using (var picker = new FolderBrowserDialog()) {
                if (Directory.Exists(location.Text)) picker.SelectedPath = location.Text;
                if (picker.ShowDialog(form) == DialogResult.OK) location.Text = picker.SelectedPath;
            }
        };
        folderPage.Controls.AddRange(new Control[] { intro, location, browse });

        var tasksIntro = new Label { Location = new Point(40, 22), Size = new Size(535, 45),
            Text = "Wybierz opcje instalacji GPS Renamera. Skróty i autostart dotyczą wszystkich użytkowników komputera." };
        var startMenu = new CheckBox { Text = "Utwórz skrót w menu Start — GPS Renamer",
            Checked = true, Location = new Point(42, 77), AutoSize = true };
        var desktop = new CheckBox { Text = "Utwórz skrót na pulpicie",
            Location = new Point(42, 110), AutoSize = true };
        var startup = new CheckBox { Text = "Uruchamiaj GPS Renamer automatycznie po zalogowaniu do Windows",
            Location = new Point(42, 143), AutoSize = true };
        taskPage.Controls.AddRange(new Control[] { tasksIntro, startMenu, desktop, startup });
        var summary = new Label { Location = new Point(40, 22), Size = new Size(535, 213) };
        finalPage.Controls.Add(summary);
        body.Controls.AddRange(new Control[] { folderPage, taskPage, finalPage });

        var footer = new Panel { Dock = DockStyle.Bottom, Height = 57 };
        var back = new Button { Text = "Wstecz", Location = new Point(275, 15), Size = new Size(97, 30) };
        var next = new Button { Text = "Dalej", Location = new Point(382, 15), Size = new Size(97, 30) };
        var cancel = new Button { Text = "Anuluj", Location = new Point(489, 15), Size = new Size(110, 30),
            DialogResult = DialogResult.Cancel };
        footer.Controls.AddRange(new Control[] { back, next, cancel });
        form.Controls.AddRange(new Control[] { body, footer, header });
        form.AcceptButton = next;
        form.CancelButton = cancel;

        var pages = new[] { folderPage, taskPage, finalPage };
        var choices = new[] { startMenu, desktop, startup };
        var titles = new[] { "Folder docelowy", "Zadania dodatkowe", "Gotowy do instalacji" };
        var subtitles = new[] { "Gdzie zainstalować GPS Renamer?", "Które zadania dodatkowe mają zostać wykonane?",
                                "Sprawdź wybrane opcje przed rozpoczęciem." };
        int step = 0;
        Action refresh = delegate {
            for (int i = 0; i < pages.Length; i++) pages[i].Visible = i == step;
            title.Text = titles[step];
            subtitle.Text = subtitles[step];
            back.Visible = step > 0;
            next.Text = step == 2 ? "Zainstaluj" : "Dalej";
            if (step == 2) {
                var lines = new System.Collections.Generic.List<string>();
                for (int i = 0; i < choices.Length; i++) if (choices[i].Checked) lines.Add(ShortcutNames[i]);
                summary.Text = Path.Combine(location.Text.Trim(), AppFolder) + "\r\n\r\n"
                    + (lines.Count > 0 ? String.Join("\r\n", lines) : "Brak zadań dodatkowych");
            }
        };
        back.Click += delegate { step--; refresh(); };
        next.Click += delegate {
            if (step < 2) {
                if (step == 0) {
                    try {
                        if (String.IsNullOrWhiteSpace(location.Text)) throw new IOException("Podaj folder instalacji.");
                        location.Text = Path.GetFullPath(location.Text.Trim());
                        if (preview && !String.Equals(location.Text, previewRoot, StringComparison.OrdinalIgnoreCase))
                            throw new IOException("W teście instalator zapisuje pliki wyłącznie w folderze testowym.");
                    } catch (Exception ex) { MessageBox.Show(form, ex.Message, AppFolder); return; }
                }
                step++;
                refresh();
                return;
            }

            next.Enabled = false;
            back.Enabled = false;
            cancel.Enabled = false;
            form.UseWaitCursor = true;
            try {
                string parent = location.Text;
                string target = Path.Combine(parent, AppFolder);
                string executable = Path.Combine(target, AppExe);
                if (!preview) {
                    using (var existing = Registry.LocalMachine.OpenSubKey(RegistryKey)) {
                        if (existing != null && Directory.Exists(existing.GetValue("InstallLocation") as string))
                            throw new IOException("Ta wersja jest już zainstalowana. Odinstaluj ją przed ponowną instalacją.");
                    }
                    PreparePrgDirectory();
                }
                Install(parent, target);
                string[] folders = preview
                    ? new[] { Path.Combine(previewRoot,"Start"), Path.Combine(previewRoot,"Desktop"), Path.Combine(previewRoot,"Startup") }
                    : new[] { Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms),
                              Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory),
                              Environment.GetFolderPath(Environment.SpecialFolder.CommonStartup) };
                var links = new System.Collections.Generic.List<string>();
                var warnings = new System.Collections.Generic.List<string>();
                for (int i = 0; i < choices.Length; i++) {
                    if (!choices[i].Checked) continue;
                    try { links.Add(CreateShortcut(executable, target, folders[i])); }
                    catch (Exception ex) { warnings.Add(ShortcutNames[i] + " — " + ex.Message); }
                }
                if (!preview) Register(target, executable, links.ToArray());
                form.UseWaitCursor = false;
                string message = "Instalacja zakończona.";
                if (warnings.Count > 0) message += "\r\n\r\n" + String.Join("\r\n", warnings);
                MessageBox.Show(form, message, AppFolder, MessageBoxButtons.OK, MessageBoxIcon.Information);
                form.Close();
            } catch (Exception ex) {
                MessageBox.Show(form, ex.Message, AppFolder, MessageBoxButtons.OK, MessageBoxIcon.Error);
                form.UseWaitCursor = false;
                next.Enabled = back.Enabled = cancel.Enabled = true;
            }
        };
        refresh();
        Application.Run(form);
        return 0;
    }

    private static void PreparePrgDirectory()
    {
        string basePath = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),
                                       "GPS Renamer");
        Directory.CreateDirectory(basePath);
        if ((File.GetAttributes(basePath) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Folder danych GPS Renamera nie może być dowiązaniem.");
        string path = Path.Combine(basePath, "PRG");
        DirectoryInfo directory = Directory.CreateDirectory(path);
        if ((directory.Attributes & FileAttributes.ReparsePoint) != 0)
            throw new IOException("Folder baz PRG nie może być dowiązaniem.");
        var security = directory.GetAccessControl();
        var users = new System.Security.Principal.SecurityIdentifier(
            System.Security.Principal.WellKnownSidType.BuiltinUsersSid, null);
        security.SetAccessRule(new System.Security.AccessControl.FileSystemAccessRule(
            users, System.Security.AccessControl.FileSystemRights.Modify,
            System.Security.AccessControl.InheritanceFlags.ContainerInherit |
            System.Security.AccessControl.InheritanceFlags.ObjectInherit,
            System.Security.AccessControl.PropagationFlags.None,
            System.Security.AccessControl.AccessControlType.Allow));
        directory.SetAccessControl(security);
    }

    private static void Install(string parent, string target)
    {
        Directory.CreateDirectory(parent);
        string temporary = Path.Combine(parent, "GPSRenamer-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temporary);
        try {
            string root = Path.GetFullPath(temporary) + Path.DirectorySeparatorChar;
            var installed = new System.Collections.Generic.List<string>();
            using (Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("GPSRenamer.Windows.zip"))
            using (var zip = new ZipArchive(payload, ZipArchiveMode.Read)) {
                foreach (ZipArchiveEntry entry in zip.Entries) {
                    string path = Path.GetFullPath(Path.Combine(root, entry.FullName));
                    if (!path.StartsWith(root, StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("Nieprawidłowa ścieżka w pakiecie.");
                    if (entry.Name.Length == 0) { Directory.CreateDirectory(path); continue; }
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    using (Stream source = entry.Open())
                    using (Stream file = new FileStream(path, FileMode.CreateNew, FileAccess.Write)) source.CopyTo(file);
                    installed.Add(entry.FullName);
                }
            }
            using (Stream source = Assembly.GetExecutingAssembly().GetManifestResourceStream("GPSRenamer.Uninstall.exe"))
            using (Stream file = new FileStream(Path.Combine(temporary, UninstallExe), FileMode.CreateNew)) source.CopyTo(file);
            installed.Add(UninstallExe);
            PrepareMicrosoftRuntime(temporary, installed);
            File.WriteAllLines(Path.Combine(temporary, "installed-files.txt"), installed);
            if (!File.Exists(Path.Combine(temporary, AppExe))) throw new InvalidDataException("Brak aplikacji EXE w pakiecie.");
            if (Directory.Exists(target)) {
                if ((File.GetAttributes(target) & FileAttributes.ReparsePoint) != 0
                    || File.Exists(Path.Combine(target, UninstallExe))
                    || File.Exists(Path.Combine(target, "installed-files.txt")))
                    throw new IOException("Folder docelowy zawiera inną instalację. Wybierz inny folder.");
                using (var sha = System.Security.Cryptography.SHA256.Create()) {
                    foreach (string relative in installed) {
                        if (relative == UninstallExe) continue;
                        string oldPath = Path.Combine(target, relative);
                        if (!File.Exists(oldPath) || Hash(sha, oldPath) != Hash(sha, Path.Combine(temporary, relative)))
                            throw new IOException("Folder docelowy nie zawiera zgodnej instalacji 11.0. Wybierz inny folder.");
                    }
                }
                File.Copy(Path.Combine(temporary, UninstallExe), Path.Combine(target, UninstallExe));
                File.Copy(Path.Combine(temporary, "installed-files.txt"), Path.Combine(target, "installed-files.txt"));
            } else {
                Directory.Move(temporary, target);
            }
        } finally {
            if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
        }
    }

    private static void PrepareMicrosoftRuntime(string target, System.Collections.Generic.List<string> installed)
    {
        string runtime = Path.Combine(Environment.SystemDirectory, "msvcp140.dll");
        const string projRuntime = "msvcp140-7c26614e1d733892c2deac7e245ce115.dll";
        string[] dependencies = { "_internal/" + projRuntime, "_internal/pyproj.libs/" + projRuntime };
        foreach (string relative in dependencies) {
            string folder = Path.GetDirectoryName(Path.Combine(target, relative));
            if (!Directory.Exists(folder) || File.Exists(Path.Combine(target, relative))) continue;
            if (!File.Exists(runtime) || !File.Exists(Path.Combine(Environment.SystemDirectory, "vcruntime140_1.dll")))
                throw new IOException("Zainstaluj bezpłatny Microsoft Visual C++ Redistributable x64 z microsoft.com i uruchom instalator ponownie.");
            File.Copy(runtime, Path.Combine(target, relative));
            installed.Add(relative);
        }
    }

    private static string Hash(System.Security.Cryptography.HashAlgorithm sha, string path)
    {
        using (var stream = File.OpenRead(path)) return Convert.ToBase64String(sha.ComputeHash(stream));
    }

    private static void Register(string target, string executable, string[] shortcuts)
    {
        using (var key = Registry.LocalMachine.CreateSubKey(RegistryKey)) {
            key.SetValue("DisplayName", AppFolder);
            key.SetValue("DisplayVersion", "11.0");
            key.SetValue("InstallLocation", target);
            key.SetValue("DisplayIcon", executable);
            key.SetValue("UninstallString", "\"" + Path.Combine(target, UninstallExe) + "\"");
            key.SetValue("Shortcuts", shortcuts, RegistryValueKind.MultiString);
            key.SetValue("NoModify", 1, RegistryValueKind.DWord);
            key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
    }

    private static string CreateShortcut(string executable, string target, string folder)
    {
        Type shellType = Type.GetTypeFromProgID("WScript.Shell");
        object shell = Activator.CreateInstance(shellType);
        Directory.CreateDirectory(folder);
        string path = Path.Combine(folder, AppFolder + ".lnk");
        object link = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { path });
        Type linkType = link.GetType();
        linkType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, link, new object[] { executable });
        linkType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, link, new object[] { target });
        linkType.InvokeMember("Save", BindingFlags.InvokeMethod, null, link, null);
        return path;
    }
}
