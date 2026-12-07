using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;
using System.Web.Script.Serialization;

internal static class Launcher
{
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern IntPtr CreateJobObject(IntPtr attributes, string name);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool SetInformationJobObject(IntPtr job, int kind, byte[] data, uint length);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32.dll")]
    private static extern bool CloseHandle(IntPtr handle);

    private const string Model = "translategemma:4b";
    private static readonly string Root = AppDomain.CurrentDomain.BaseDirectory;
    private static IntPtr job;

    [STAThread]
    private static int Main(string[] args)
    {
        bool test = args.Length == 1 && args[0] == "--smoke-test";
        try
        {
            Run(test);
            return 0;
        }
        catch (Exception error)
        {
            File.AppendAllText(Path.Combine(Root, "FormaTranslate-error.log"), error + Environment.NewLine);
            if (!test) MessageBox.Show(error.Message, "FormaTranslate", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
        finally
        {
            if (job != IntPtr.Zero) CloseHandle(job);
        }
    }

    private static void Run(bool test)
    {
        string data = Directory.CreateDirectory(Path.Combine(Root, "data")).FullName;
        using (var appLock = new FileStream(Path.Combine(data, "launcher.lock"), FileMode.OpenOrCreate,
                   FileAccess.ReadWrite, FileShare.None))
        {
            InitializeJob();
            var listener = new TcpListener(IPAddress.Loopback, 0);
            listener.Start();
            int port = ((IPEndPoint)listener.LocalEndpoint).Port;
            listener.Stop();
            string host = "127.0.0.1:" + port;
            string url = "http://" + host;
            var environment = new Dictionary<string, string>
            {
                {"OLLAMA_HOST", host},
                {"OLLAMA_NO_CLOUD", "1"},
                {"OLLAMA_MODELS", Path.Combine(Root, "models")},
                {"USERPROFILE", data},
                {"HOME", data},
                {"APPDATA", data},
                {"LOCALAPPDATA", data},
                {"TEMP", Directory.CreateDirectory(Path.Combine(data, "tmp")).FullName},
                {"TMP", Path.Combine(data, "tmp")},
                {"FORMA_DATA_DIR", data},
                {"FORMA_BABELDOC_CACHE_DIR", Path.Combine(data, "babeldoc")},
                {"HF_HUB_OFFLINE", "1"},
                {"TRANSFORMERS_OFFLINE", "1"},
                {"OPENAI_BASE_URL", url + "/v1"},
                {"OPENAI_MODEL", Model},
                {"OPENAI_API_KEY", "local"},
                {"FORMA_API_MODE", "chat"},
                {"FORMA_REQUEST_TIMEOUT", "300"},
                {"FORMA_MAX_PARALLEL_REQUESTS", "1"},
                {"FORMA_PARALLEL_DOCUMENTS", "1"},
                {"NO_PROXY", "localhost,127.0.0.1"}
            };
            if (test) environment["FORMA_BRIDGE_TEST_LOG"] = Path.Combine(data, "bridge-test.log");
            string portFile = Path.Combine(data, "bridge-port.txt");
            File.Delete(portFile);
            using (Process bridge = Start(Path.Combine("bridge", "bridge.exe"),
                "--engine-port " + port + " --port-file \"" + portFile + "\"", environment))
            {
                for (int attempt = 0; !File.Exists(portFile); attempt++)
                {
                    if (bridge.HasExited || attempt >= 120)
                        throw new InvalidOperationException("Nie udało się uruchomić lokalnego adaptera tłumaczenia.");
                    Thread.Sleep(250);
                }
                string connection = "http://127.0.0.1:" + int.Parse(File.ReadAllText(portFile));
                environment["OPENAI_BASE_URL"] = connection + "/v1";
                ConfigurePreferences(data, connection);
                InitializeWorkspace(data);
                RunApplication(test, data, url, environment);
            }
        }
    }

    private static void RunApplication(bool test, string data, string url, Dictionary<string, string> environment)
    {
        using (var status = new Form { Text = "FormaTranslate", Width = 440, Height = 115,
                   StartPosition = FormStartPosition.CenterScreen, ControlBox = false })
        {
            var label = new Label { Text = "Ładowanie TranslateGemma 4B…", Dock = DockStyle.Fill,
                TextAlign = System.Drawing.ContentAlignment.MiddleCenter };
            status.Controls.Add(label);
            if (!test) status.Show();
            using (Process server = Start(Path.Combine("engine", "ollama.exe"), "serve", environment))
            {
                for (int attempt = 0; ; attempt++)
                {
                    Application.DoEvents();
                    if (server.HasExited) throw new InvalidOperationException("Ollama zakończyła pracę przed uruchomieniem modelu.");
                    try
                    {
                        Request(url + "/api/version", null, 1000);
                        break;
                    }
                    catch (WebException)
                    {
                        if (attempt >= 120) throw;
                        Thread.Sleep(250);
                    }
                }
                Request(url + "/api/generate", "{\"model\":\"" + Model + "\",\"stream\":false,\"keep_alive\":-1}", 300000);
                if (test)
                {
                    File.WriteAllText(Path.Combine(data, "smoke-test.json"), Request(url + "/api/ps", null, 1000));
                    TestTranslations(data, environment);
                    try { TestDocuments(data, environment); }
                    finally { TestGui(data, environment); }
                    return;
                }
                label.Text = "TranslateGemma 4B jest gotowa do tłumaczenia.";
                Application.DoEvents();
                using (Process app = Start(ApplicationFile(), "", environment))
                {
                    Thread.Sleep(1000);
                    status.Hide();
                    app.WaitForExit();
                    if (app.ExitCode != 0)
                        throw new InvalidOperationException("FormaTranslate zakończyła pracę z kodem " + app.ExitCode);
                }
            }
        }
    }

    private static string ApplicationFile()
    {
        string[] applications = Directory.GetFiles(Root, "Forma-windows-x86_64*.exe");
        if (applications.Length != 1) throw new InvalidOperationException("Brak jednoznacznego pliku FormaTranslate.");
        return Path.GetFileName(applications[0]);
    }

    private static void InitializeWorkspace(string data)
    {
        string path = Path.Combine(data, "workspace.json");
        if (File.Exists(path)) return;
        File.WriteAllText(path,
            "{\"version\":1,\"selected\":\"\",\"mode\":\"translation\",\"history\":[],\"navigation\":{}," +
            "\"options\":{\"sourceLanguage\":\"en\",\"targetLanguage\":\"pl\",\"domain\":\"Загальна тематика\"," +
            "\"review\":false,\"autoGlossary\":false}}", new UTF8Encoding(false));
    }

    private static void TestGui(string data, Dictionary<string, string> environment)
    {
        string screenshot = Path.Combine(data, "window.png");
        var settings = new Dictionary<string, string>(environment) {{"QT_QUICK_BACKEND", "software"}};
        using (Process app = Start(ApplicationFile(), "gui --screenshot \"" + screenshot + "\"", settings))
        {
            if (!app.WaitForExit(60000))
            {
                app.Kill();
                throw new InvalidOperationException("Interfejs FormaTranslate nie odpowiedział.");
            }
            if (app.ExitCode != 0 || !File.Exists(screenshot) || new FileInfo(screenshot).Length == 0)
                throw new InvalidOperationException("Nie udało się uruchomić interfejsu FormaTranslate.");
        }
    }

    private static void ConfigurePreferences(string data, string url)
    {
        var serializer = new JavaScriptSerializer();
        string path = Path.Combine(data, "preferences.json");
        var preferences = File.Exists(path)
            ? serializer.Deserialize<Dictionary<string, object>>(File.ReadAllText(path))
            : new Dictionary<string, object>();
        preferences["base_url"] = url + "/v1";
        preferences["api_mode"] = "chat";
        preferences["model"] = Model;
        preferences["review_model"] = "";
        preferences["credential_mode"] = "none";
        string pending = path + ".tmp";
        File.WriteAllText(pending, serializer.Serialize(preferences), new UTF8Encoding(false));
        if (File.Exists(path)) File.Replace(pending, path, null);
        else File.Move(pending, path);
    }

    private static void TestTranslations(string data, Dictionary<string, string> environment)
    {
        string[,] cases =
        {
            {"en", "pl", "Replace the damaged pump. Dimension: 12.5 mm ±0.1 mm. ISO 2768."},
            {"de", "pl", "Ersetzen Sie die beschädigte Pumpe. Maß: 12.5 mm ±0.1 mm. ISO 2768."},
            {"pl", "en", "Wymień uszkodzoną pompę. Wymiar: 12.5 mm ±0.1 mm. ISO 2768."},
            {"pl", "de", "Wymień uszkodzoną pompę. Wymiar: 12.5 mm ±0.1 mm. ISO 2768."}
        };
        for (int index = 0; index < cases.GetLength(0); index++)
        {
            string pair = cases[index, 0] + "-" + cases[index, 1];
            string test = Directory.CreateDirectory(Path.Combine(data, pair)).FullName;
            string source = Path.Combine(test, "fixture.txt");
            string output = Path.Combine(test, "results");
            File.WriteAllText(source, cases[index, 2], new UTF8Encoding(false));
            string options = string.Format("translate \"{0}\" --output \"{1}\" --source {2} --target {3} --no-review --no-auto-glossary",
                source, output, cases[index, 0], cases[index, 1]);
            using (Process translation = Start(ApplicationFile(), options, environment))
            {
                if (!translation.WaitForExit(360000) || translation.ExitCode != 0)
                    throw new InvalidOperationException("Test CLI nie powiódł się: " + pair);
            }
            string[] results = Directory.GetFiles(output, "*.txt", SearchOption.AllDirectories);
            if (results.Length != 1) throw new InvalidOperationException("Brak tłumaczenia: " + pair);
            string translated = File.ReadAllText(results[0]);
            if (translated.Trim() == cases[index, 2] || !translated.Contains("12.5 mm") ||
                !translated.Contains("±0.1 mm") || !translated.Contains("ISO 2768"))
                throw new InvalidOperationException("Niepoprawny wynik testu: " + pair + Environment.NewLine + translated);
            File.AppendAllText(Path.Combine(data, "translation-tests.log"), pair + ": " + translated + Environment.NewLine);
        }
    }

    private static void TestDocuments(string data, Dictionary<string, string> environment)
    {
        string fixtures = Path.Combine(Root, "ci-fixtures");
        if (!Directory.Exists(fixtures)) return;
        var failures = new List<string>();
        foreach (string name in new[] {"technical", "drawing", "scan"})
        {
            string source = Path.Combine(fixtures, name + ".pdf");
            string output = Path.Combine(data, name);
            string options = string.Format("translate \"{0}\" --output \"{1}\" --source en --target pl --no-review --no-auto-glossary",
                source, output);
            using (Process translation = Start(ApplicationFile(), options, environment))
            {
                if (!translation.WaitForExit(480000))
                {
                    translation.Kill();
                    failures.Add(name + ": timeout");
                }
                else if (translation.ExitCode != 0)
                {
                    failures.Add(name + ": exit code " + translation.ExitCode);
                    if (name == "technical") DiagnosePdf(data, options, environment);
                }
            }
        }
        if (failures.Count != 0)
            throw new InvalidOperationException("Testy dokumentów: " + string.Join(", ", failures));
    }

    private static void DiagnosePdf(string data, string options, Dictionary<string, string> environment)
    {
        string python = Environment.GetEnvironmentVariable("FORMA_CI_PYTHON");
        if (string.IsNullOrEmpty(python)) return;
        string[] workers = Directory.GetFiles(Root, "babeldoc.exe", SearchOption.AllDirectories);
        if (workers.Length != 1) return;
        var info = new ProcessStartInfo(python, "-m forma " + options)
        {
            UseShellExecute = false, WorkingDirectory = Root, CreateNoWindow = true,
            RedirectStandardOutput = true, RedirectStandardError = true
        };
        foreach (var setting in environment) info.EnvironmentVariables[setting.Key] = setting.Value;
        info.EnvironmentVariables["FORMA_BABELDOC_PATH"] = workers[0];
        info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
        info.StandardOutputEncoding = Encoding.UTF8;
        info.StandardErrorEncoding = Encoding.UTF8;
        using (Process diagnostic = Process.Start(info))
        {
            var stdout = diagnostic.StandardOutput.ReadToEndAsync();
            var stderr = diagnostic.StandardError.ReadToEndAsync();
            if (!diagnostic.WaitForExit(180000))
            {
                diagnostic.Kill();
                diagnostic.WaitForExit();
            }
            File.WriteAllText(Path.Combine(data, "pdf-debug.log"), stdout.Result + stderr.Result);
        }
    }

    private static string Request(string url, string json, int timeout)
    {
        var request = (HttpWebRequest)WebRequest.Create(url);
        request.Proxy = null;
        request.Timeout = timeout;
        request.ReadWriteTimeout = timeout;
        if (json != null)
        {
            byte[] body = Encoding.UTF8.GetBytes(json);
            request.Method = "POST";
            request.ContentType = "application/json";
            request.ContentLength = body.Length;
            using (Stream stream = request.GetRequestStream()) stream.Write(body, 0, body.Length);
        }
        using (WebResponse response = request.GetResponse())
        using (var reader = new StreamReader(response.GetResponseStream()))
            return reader.ReadToEnd();
    }

    private static void InitializeJob()
    {
        job = CreateJobObject(IntPtr.Zero, null);
        byte[] limits = new byte[144];
        // JOBOBJECT_EXTENDED_LIMIT_INFORMATION (x64), LimitFlags offset 16.
        BitConverter.GetBytes(0x2000).CopyTo(limits, 16);
        if (job == IntPtr.Zero || !SetInformationJobObject(job, 9, limits, (uint)limits.Length))
            throw new System.ComponentModel.Win32Exception();
    }

    private static Process Start(string relativePath, string arguments, Dictionary<string, string> environment)
    {
        var info = new ProcessStartInfo(Path.Combine(Root, relativePath), arguments)
        {
            UseShellExecute = false,
            WorkingDirectory = Root,
            CreateNoWindow = true
        };
        foreach (var setting in environment) info.EnvironmentVariables[setting.Key] = setting.Value;
        Process process = Process.Start(info);
        if (!AssignProcessToJobObject(job, process.Handle))
        {
            int error = Marshal.GetLastWin32Error();
            if (!process.HasExited) process.Kill();
            process.Dispose();
            throw new System.ComponentModel.Win32Exception(error);
        }
        return process;
    }
}
