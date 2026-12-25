using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Win32;

internal static class Removal
{
#if LEGACY_1014
    private const string Version = "10.0.14";
    private const string KeyName = "GPSRenamer." + Version;
    private const string Name = "GPS Renamer " + Version;
    private const string ExeName = "GPS_Renamer_" + Version;
#else
    // 12.1: jedna instalacja „GPS Renamer” bez numeru wersji w nazwie folderu, wpisu i pliku EXE.
    private const string Version = "19.01";
    private const string KeyName = "GPSRenamer";
    private const string Name = "GPS Renamer";
    private const string ExeName = "GPS_Renamer";
#endif
    private const string RegistryRoot = @"Software\Microsoft\Windows\CurrentVersion\Uninstall";
    private const string RegistryKey = RegistryRoot + @"\" + KeyName;
    private const string Manifest = "installed-files.txt";
    private static readonly Regex WorkerName = new Regex(@"^GPS-Renamer-Uninstall-[0-9a-f]{32}\.exe$",
                                                           RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    [STAThread]
    private static int Main(string[] args)
    {
        bool worker = args.Length == 2 && args[0] == "--remove";
        try {
#if UNINSTALL_TEST
            if (args.Length == 2 && args[0] == "--test-fixture") {
                string fixture = Path.GetFullPath(args[1]);
                if (!File.Exists(Path.Combine(fixture, "uninstall-fixture.marker"))) return 2;
                RemoveFiles(Path.Combine(fixture, Name));
                var warnings = new List<string>();
                RemoveSettings(Path.Combine(fixture, "Roaming"), warnings);
                File.WriteAllLines(Path.Combine(fixture, "warnings.txt"), warnings);
                return 0;
            }
            if (args.Length == 1 && args[0] == "--test-worker-cleanup") {
                ScheduleWorkerCleanup();
                return 0;
            }
#endif
            var principal = new System.Security.Principal.WindowsPrincipal(System.Security.Principal.WindowsIdentity.GetCurrent());
            if (!principal.IsInRole(System.Security.Principal.WindowsBuiltInRole.Administrator)) {
                if (worker) return 2;
                Process.Start(new ProcessStartInfo(Application.ExecutablePath) { Verb = "runas", UseShellExecute = true });
                return 0;
            }
            string target;
            string[] shortcuts;
            using (var key = Registry.LocalMachine.OpenSubKey(RegistryKey)) {
                if (key == null) throw new IOException("Nie znaleziono zarejestrowanej instalacji " + Name + ".");
                target = key.GetValue("InstallLocation") as string;
                shortcuts = key.GetValue("Shortcuts") as string[] ?? new string[0];
            }
            if (!worker) {
                RequireAppClosed(target);
                if (MessageBox.Show("Czy odinstalować " + Name + "? Bazy PRG, zdjęcia, raporty i zapisane decyzje adresowe zostaną zachowane.",
                    Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return 0;
                string helper = Path.Combine(Path.GetTempPath(), "GPS-Renamer-Uninstall-" + Guid.NewGuid().ToString("N") + ".exe");
                File.Copy(Application.ExecutablePath, helper);
                try {
                    Process.Start(new ProcessStartInfo(helper, "--remove " + Process.GetCurrentProcess().Id) {
                        UseShellExecute = false, WorkingDirectory = Path.GetTempPath()
                    });
                } catch {
                    File.Delete(helper);
                    throw;
                }
                return 0;
            }

            try {
                using (var parent = Process.GetProcessById(int.Parse(args[1])))
                    if (!parent.WaitForExit(15000)) throw new IOException("Poprzedni proces deinstalatora nadal działa.");
            } catch (ArgumentException) { }
            RequireAppClosed(target);
            var warningsAfterRemoval = new List<string>();
            if (RemoveFiles(target)) warningsAfterRemoval.Add("W folderze instalacji pozostały pliki spoza listy instalatora.");
            RemoveShortcuts(shortcuts);
            Registry.LocalMachine.DeleteSubKeyTree(RegistryKey, false);
            if (!HasOtherInstallations())
                RemoveSettings(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), warningsAfterRemoval);
            string message = "Program odinstalowano. Bazy PRG, zdjęcia, raporty i decyzje adresowe zostały zachowane.";
            if (warningsAfterRemoval.Count != 0) message += "\r\n\r\n" + String.Join("\r\n", warningsAfterRemoval);
            MessageBox.Show(message, Name, MessageBoxButtons.OK,
                            warningsAfterRemoval.Count != 0 ? MessageBoxIcon.Warning : MessageBoxIcon.Information);
            return 0;
        } catch (Exception ex) {
            MessageBox.Show(ex.Message, Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        } finally {
            if (worker) {
                try { ScheduleWorkerCleanup(); }
                catch (Exception ex) {
                    MessageBox.Show("Nie udało się zaplanować usunięcia pliku pomocniczego: " + ex.Message,
                                    Name, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                }
            }
        }
    }

    private static void RequireAppClosed(string target)
    {
        if (String.IsNullOrWhiteSpace(target))
            throw new IOException("Nieprawidłowy folder instalacji.");
        string name = ExeName;
        string installedExe = Path.GetFullPath(Path.Combine(target, name + ".exe"));
        foreach (Process app in Process.GetProcessesByName(name)) {
            using (app) {
                try {
                    if (String.Equals(app.MainModule.FileName, installedExe, StringComparison.OrdinalIgnoreCase))
                        throw new IOException("Zamknij " + Name + " przed odinstalowaniem.");
                } catch (InvalidOperationException) {
                    // The running process exited before its executable could be read.
                }
            }
        }
    }

    private static bool HasOtherInstallations()
    {
        foreach (RegistryKey hive in new[] { Registry.LocalMachine, Registry.CurrentUser }) {
            using (var root = hive.OpenSubKey(RegistryRoot)) {
                if (root == null) continue;
                if (root.GetSubKeyNames().Any(name =>
                    name.StartsWith("GPSRenamer.", StringComparison.OrdinalIgnoreCase)
                    && !String.Equals(name, KeyName, StringComparison.OrdinalIgnoreCase))) return true;
            }
        }
        return false;
    }

    private static void ScheduleWorkerCleanup()
    {
        string helper = Path.GetFullPath(Application.ExecutablePath);
        string temp = Path.GetFullPath(Path.GetTempPath()).TrimEnd(Path.DirectorySeparatorChar);
        if (!WorkerName.IsMatch(Path.GetFileName(helper)) ||
            !String.Equals(Path.GetDirectoryName(helper), temp, StringComparison.OrdinalIgnoreCase)) return;
        // Run a system binary with a literal path, and delete only this worker after its process exits.
        const string cleanup = @"
$p=[IO.Path]::GetFullPath($env:GPS_RENAMER_WORKER)
$t=[IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd([IO.Path]::DirectorySeparatorChar)
if (-not [string]::Equals([IO.Path]::GetDirectoryName($p),$t,[StringComparison]::OrdinalIgnoreCase)) { exit 2 }
if ([IO.Path]::GetFileName($p) -notmatch '^GPS-Renamer-Uninstall-[0-9a-f]{32}\.exe$') { exit 2 }
Wait-Process -Id ([int]$env:GPS_RENAMER_WORKER_PID) -ErrorAction SilentlyContinue
for ($i=0; $i -lt 12; $i++) {
    if (-not (Test-Path -LiteralPath $p)) { exit 0 }
    try { Remove-Item -LiteralPath $p -Force -ErrorAction Stop; exit 0 }
    catch { Start-Sleep -Milliseconds 250 }
}
exit 1
";
        string encoded = Convert.ToBase64String(Encoding.Unicode.GetBytes(cleanup));
        var start = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,
                          @"WindowsPowerShell\v1.0\powershell.exe"), "-NoProfile -NonInteractive -EncodedCommand " + encoded) {
            UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = temp
        };
        start.EnvironmentVariables["GPS_RENAMER_WORKER"] = helper;
        start.EnvironmentVariables["GPS_RENAMER_WORKER_PID"] = Process.GetCurrentProcess().Id.ToString();
        using (Process.Start(start)) { }
    }

    private static void RemoveShortcuts(string[] installed)
    {
        var folders = new[] { Environment.SpecialFolder.CommonPrograms,
                              Environment.SpecialFolder.CommonDesktopDirectory, Environment.SpecialFolder.CommonStartup };
        foreach (var folder in folders) {
            string shortcut = Path.Combine(Environment.GetFolderPath(folder), Name + ".lnk");
            if (installed.Contains(shortcut, StringComparer.OrdinalIgnoreCase) && File.Exists(shortcut))
                File.Delete(shortcut);
        }
    }

    private static bool IsLinked(string path)
    {
        return (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;
    }

    private static void RequireUnlinked(string path)
    {
        for (string part = path; !String.IsNullOrEmpty(part); part = Path.GetDirectoryName(part))
            if ((Directory.Exists(part) || File.Exists(part)) && IsLinked(part))
                throw new IOException("Pominięto dowiązanie w ścieżce: " + part);
    }

    private static void DeleteEmptyDirectory(string directory)
    {
        if (Directory.Exists(directory) && !IsLinked(directory) && !Directory.EnumerateFileSystemEntries(directory).Any())
            Directory.Delete(directory);
    }

    private static bool RemoveFiles(string target)
    {
        if (String.IsNullOrWhiteSpace(target)) throw new IOException("Nieprawidłowy folder instalacji.");
        target = Path.GetFullPath(target).TrimEnd(Path.DirectorySeparatorChar);
        if (!String.Equals(Path.GetFileName(target), Name, StringComparison.OrdinalIgnoreCase))
            throw new IOException("Nieprawidłowy folder instalacji.");
        if (!Directory.Exists(target)) return false;
        RequireUnlinked(target);
        string root = target + Path.DirectorySeparatorChar;
        string manifest = Path.Combine(root, Manifest);
        RequireUnlinked(manifest);
        var paths = File.ReadAllLines(manifest).Where(line => line.Length > 0)
            .Select(line => Path.GetFullPath(Path.Combine(root, line))).ToArray();
        if (paths.Any(path => !path.StartsWith(root, StringComparison.OrdinalIgnoreCase)
                           || String.Equals(path, manifest, StringComparison.OrdinalIgnoreCase)))
            throw new IOException("Nieprawidłowa lista plików instalacji.");
        foreach (var path in paths) RequireUnlinked(path);
        foreach (var path in paths) if (File.Exists(path)) File.Delete(path);
        foreach (var directory in Directory.GetDirectories(target)) PruneEmptyTree(directory);
        File.Delete(manifest);
        DeleteEmptyDirectory(target);
        return Directory.Exists(target);
    }

    private static void PruneEmptyTree(string directory)
    {
        if (IsLinked(directory)) return;
        foreach (string child in Directory.GetDirectories(directory)) PruneEmptyTree(child);
        DeleteEmptyDirectory(directory);
    }

    private static void RemoveSettings(string roaming, List<string> warnings)
    {
        if (!String.IsNullOrWhiteSpace(roaming)) TryRemove(() => {
            var profile = Path.Combine(Path.GetFullPath(roaming), "GPS_Renamer");
            string settings = Path.Combine(profile, "settings.json");
            RequireUnlinked(settings);
            if (File.Exists(settings)) File.Delete(settings);
            DeleteEmptyDirectory(profile);
        }, warnings);
    }

    private static void TryRemove(Action remove, List<string> warnings)
    {
        try { remove(); }
        catch (Exception ex) { warnings.Add(ex.Message); }
    }
}
