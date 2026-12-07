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
                        return;
                    }
                    label.Text = "TranslateGemma 4B jest gotowa do tłumaczenia.";
                    Application.DoEvents();
                    string[] applications = Directory.GetFiles(Root, "Forma-windows-x86_64*.exe");
                    if (applications.Length != 1) throw new InvalidOperationException("Brak jednoznacznego pliku FormaTranslate.");
                    using (Process app = Start(Path.GetFileName(applications[0]), "", environment))
                    {
                        Thread.Sleep(1000);
                        status.Hide();
                        app.WaitForExit();
                    }
                }
            }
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
