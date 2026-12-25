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
    // 12.1: jeden folder i jeden wpis „GPS Renamer” bez numeru wersji — kolejne wersje aktualizują instalację.
    private const string Version = "19.01";
    private const string UpdateArgument = "--aktualizacja";
    private const string AppFolder = "GPS Renamer";
    private const string AppExe = "GPS_Renamer.exe";
    private const string UninstallExe = "Odinstaluj.exe";
    private const string RegistryKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\GPSRenamer";

    private static readonly string[] ShortcutNames = { "Menu Start", "Pulpit", "Autostart" };

    [STAThread]
    private static int Main(string[] args)
    {
        bool preview = args.Length == 2 && args[0] == "--preview-wizard";
        // 19.01: uruchomiony przez program po pobraniu nowej wersji — folder i skróty jak dotychczas, od razu ostatnia strona.
        bool update = args.Length == 1 && args[0] == UpdateArgument;
        string previewRoot = preview ? Path.GetFullPath(args[1]) : null;
        if (preview && !Directory.Exists(previewRoot)) return 2;

        var principal = new System.Security.Principal.WindowsPrincipal(System.Security.Principal.WindowsIdentity.GetCurrent());
        if (!preview && !principal.IsInRole(System.Security.Principal.WindowsBuiltInRole.Administrator)) {
            try {
                Process.Start(new ProcessStartInfo(Application.ExecutablePath) { Verb = "runas", UseShellExecute = true,
                    Arguments = update ? UpdateArgument : "" });
                return 0;
            } catch (System.ComponentModel.Win32Exception) { return 1; }
        }

        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var form = new Form {
            Text = "Instalacja — GPS Renamer (wersja " + Version + ")",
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
            Text = "Wybierz folder nadrzędny. Instalator utworzy w nim folder GPS Renamer (istniejącą instalację zaktualizuje)." };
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
        var summary = new Label { Location = new Point(40, 22), Size = new Size(535, 170) };
        var launch = new CheckBox { Text = "Uruchom GPS Renamer po zakończeniu instalacji",
            Checked = true, Location = new Point(42, 200), AutoSize = true };
        finalPage.Controls.AddRange(new Control[] { summary, launch });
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
        // 12.3: okno nie jest modalne (Application.Run), więc samo DialogResult go nie zamyka — „Anuluj” zamyka jawnie.
        cancel.Click += delegate { form.Close(); };

        var pages = new[] { folderPage, taskPage, finalPage };
        var choices = new[] { startMenu, desktop, startup };
        var titles = new[] { "Folder docelowy", "Zadania dodatkowe", "Gotowy do instalacji" };
        var subtitles = new[] { "Gdzie zainstalować GPS Renamer?", "Które zadania dodatkowe mają zostać wykonane?",
                                "Sprawdź wybrane opcje przed rozpoczęciem." };
        int step = 0;
        if (update && UsePreviousChoices(location, choices)) step = 2;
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

            {
                // 12.3: przed instalacją upewnij się, że GPS Renamer jest zamknięty (inaczej pliku EXE nie da się podmienić).
                string checkTarget = Path.Combine(location.Text, AppFolder);
                while (!preview && IsAppRunning(checkTarget)) {
                    var answer = MessageBox.Show(form,
                        "GPS Renamer jest uruchomiony.\r\n\r\nZamknij program (także okno „Sprawdź i zmień nazwy”) i kliknij „Ponów”.\r\n" +
                        "„Anuluj” wraca do instalatora bez zmian.",
                        AppFolder, MessageBoxButtons.RetryCancel, MessageBoxIcon.Warning);
                    if (answer != DialogResult.Retry) return;
                }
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
                        string previous = existing == null ? null : existing.GetValue("InstallLocation") as string;
                        if (!String.IsNullOrEmpty(previous) && Directory.Exists(previous)
                            && !String.Equals(Path.GetFullPath(previous).TrimEnd('\\'), Path.GetFullPath(target).TrimEnd('\\'),
                                              StringComparison.OrdinalIgnoreCase))
                            throw new IOException("GPS Renamer jest już zainstalowany w folderze:\r\n" + previous +
                                "\r\n\r\nWybierz ten sam folder nadrzędny, aby zaktualizować program, albo najpierw go odinstaluj.");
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
                if (launch.Checked && !preview) {
                    // Instalator działa jako administrator; start przez Eksploratora uruchamia program
                    // jako zwykły użytkownik (bez uprawnień administratora).
                    try { Process.Start(new ProcessStartInfo("explorer.exe", "\"" + executable + "\"") { UseShellExecute = false }); }
                    catch (Exception ex) { MessageBox.Show(form, "Nie udało się uruchomić programu: " + ex.Message, AppFolder); }
                }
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

    private static bool UsePreviousChoices(TextBox location, CheckBox[] choices)
    {
        using (var existing = Registry.LocalMachine.OpenSubKey(RegistryKey)) {
            string previous = existing == null ? null : existing.GetValue("InstallLocation") as string;
            if (String.IsNullOrEmpty(previous) || !Directory.Exists(previous)) return false;
            previous = Path.GetFullPath(previous).TrimEnd('\\');
            if (!String.Equals(Path.GetFileName(previous), AppFolder, StringComparison.OrdinalIgnoreCase)) return false;
            location.Text = Path.GetDirectoryName(previous);
            string[] links = existing.GetValue("Shortcuts") as string[] ?? new string[0];
            string[] folders = { Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms),
                                 Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory),
                                 Environment.GetFolderPath(Environment.SpecialFolder.CommonStartup) };
            for (int i = 0; i < choices.Length; i++) {
                string link = Path.Combine(folders[i], AppFolder + ".lnk");
                choices[i].Checked = Array.Exists(links, item => String.Equals(item, link, StringComparison.OrdinalIgnoreCase));
            }
            return true;
        }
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

    private static bool IsAppRunning(string target)
    {
        string name = Path.GetFileNameWithoutExtension(AppExe);
        foreach (Process process in Process.GetProcessesByName(name)) {
            process.Dispose();
            return true;
        }
        string executable = Path.Combine(target, AppExe);
        if (!File.Exists(executable)) return false;
        try {
            using (new FileStream(executable, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { }
            return false;
        } catch (IOException) {
            return true;  // plik zablokowany — program (albo jego proces w tle) nadal działa
        } catch (UnauthorizedAccessException) {
            return false;
        }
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
            File.WriteAllLines(Path.Combine(temporary, "installed-files.txt"), installed);
            if (!File.Exists(Path.Combine(temporary, AppExe))) throw new InvalidDataException("Brak aplikacji EXE w pakiecie.");
            if (Directory.Exists(target)) {
                // 12.1: aktualizacja — usuwamy tylko pliki poprzedniej instalacji (z jej spisu), potem kopiujemy nowe.
                if ((File.GetAttributes(target) & FileAttributes.ReparsePoint) != 0)
                    throw new IOException("Folder docelowy nie może być dowiązaniem. Wybierz inny folder.");
                string manifest = Path.Combine(target, "installed-files.txt");
                if (!File.Exists(manifest) && Directory.GetFileSystemEntries(target).Length > 0)
                    throw new IOException("Folder docelowy zawiera inne pliki. Wybierz inny folder.");
                if (File.Exists(manifest)) RemovePrevious(target, manifest);
                CopyTree(temporary, target);
            } else {
                Directory.Move(temporary, target);
            }
        } finally {
            if (Directory.Exists(temporary)) Directory.Delete(temporary, true);
        }
    }

    private static void RemovePrevious(string target, string manifest)
    {
        string root = Path.GetFullPath(target).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        foreach (string line in File.ReadAllLines(manifest)) {
            string relative = line.Trim();
            if (relative.Length == 0) continue;
            string path = Path.GetFullPath(Path.Combine(root, relative));
            if (!path.StartsWith(root, StringComparison.OrdinalIgnoreCase)) continue;
            if (File.Exists(path)) File.Delete(path);
        }
        File.Delete(manifest);
        string[] folders = Directory.GetDirectories(target, "*", SearchOption.AllDirectories);
        Array.Sort(folders, (a, b) => b.Length.CompareTo(a.Length));
        foreach (string folder in folders)
            if (Directory.GetFileSystemEntries(folder).Length == 0) Directory.Delete(folder);
    }

    private static void CopyTree(string source, string target)
    {
        string root = Path.GetFullPath(source).TrimEnd(Path.DirectorySeparatorChar);
        foreach (string folder in Directory.GetDirectories(root, "*", SearchOption.AllDirectories))
            Directory.CreateDirectory(Path.Combine(target, folder.Substring(root.Length + 1)));
        foreach (string file in Directory.GetFiles(root, "*", SearchOption.AllDirectories))
            File.Copy(file, Path.Combine(target, file.Substring(root.Length + 1)), true);
    }

    private static string Hash(System.Security.Cryptography.HashAlgorithm sha, string path)
    {
        using (var stream = File.OpenRead(path)) return Convert.ToBase64String(sha.ComputeHash(stream));
    }

    private static void Register(string target, string executable, string[] shortcuts)
    {
        using (var key = Registry.LocalMachine.CreateSubKey(RegistryKey)) {
            key.SetValue("DisplayName", AppFolder);
            key.SetValue("DisplayVersion", Version);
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
