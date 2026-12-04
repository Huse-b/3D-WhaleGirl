using System;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Windows.Forms;

internal static class Launcher
{
    [DllImport("user32.dll")] private static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
    [DllImport("user32.dll")] private static extern bool SetForegroundWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern bool IsWindow(IntPtr window);
    [DllImport("user32.dll")] private static extern bool AttachThreadInput(uint first, uint second, bool attach);
    [DllImport("kernel32.dll")] private static extern uint GetCurrentThreadId();

    private static string Quote(string value)
    {
        // All forwarded values are single Windows command-line arguments.
        var text = new StringBuilder("\"");
        int slashes = 0;
        foreach (char c in value)
        {
            if (c == '\\') { slashes++; continue; }
            if (c == '"') { text.Append('\\', slashes * 2 + 1); text.Append(c); slashes = 0; continue; }
            text.Append('\\', slashes); slashes = 0; text.Append(c);
        }
        text.Append('\\', slashes * 2);
        return text.Append('"').ToString();
    }

    private static void Restore(IntPtr target, IntPtr foreground)
    {
        if (target == IntPtr.Zero || !IsWindow(target)) return;
        uint ignored;
        uint foregroundThread = GetWindowThreadProcessId(foreground, out ignored);
        uint currentThread = GetCurrentThreadId();
        bool attached = foregroundThread != 0 && foregroundThread != currentThread
            && AttachThreadInput(currentThread, foregroundThread, true);
        try { SetForegroundWindow(target); }
        finally { if (attached) AttachThreadInput(currentThread, foregroundThread, false); }
    }

    [STAThread]
    private static int Main(string[] args)
    {
        bool created;
        using (var single = new Mutex(true, @"Local\WhaleGirl3D.Prototype", out created))
        {
            if (!created)
            {
                MessageBox.Show("小鲸 3D 已在运行，请从托盘恢复窗口。", "小鲸 3D 原型");
                return 0;
            }
            try
            {
                string root = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, ".."));
                string engine = Path.Combine(root, @"runtime\Godot_v4.7.2-stable_win64.exe");
                if (!File.Exists(engine))
                {
                    MessageBox.Show("未找到运行工具，请保留完整的小鲸 3D 文件夹。", "小鲸 3D 原型");
                    return 2;
                }
                IntPtr desired = GetForegroundWindow();
                var arguments = new StringBuilder("--path ").Append(Quote(root)).Append(" --");
                foreach (string arg in args) arguments.Append(' ').Append(Quote(arg));
                var info = new ProcessStartInfo(engine, arguments.ToString());
                info.WorkingDirectory = root;
                info.UseShellExecute = false;
                info.CreateNoWindow = true;
                using (Process game = Process.Start(info))
                {
                    var clock = Stopwatch.StartNew();
                    long readyAt = -1;
                    uint self = (uint)Process.GetCurrentProcess().Id;
                    // Keep the last user-selected external window. Restore only when
                    // our own engine activates during boot; never override another app.
                    while (!game.HasExited && clock.ElapsedMilliseconds < 60000)
                    {
                        IntPtr foreground = GetForegroundWindow();
                        uint owner;
                        GetWindowThreadProcessId(foreground, out owner);
                        if (owner == (uint)game.Id) Restore(desired, foreground);
                        else if (foreground != IntPtr.Zero && owner != self) desired = foreground;
                        if (clock.ElapsedMilliseconds % 100 < 8)
                        {
                            game.Refresh();
                            if (game.MainWindowTitle == "WhaleGirl3D Prototype" && readyAt < 0)
                                readyAt = clock.ElapsedMilliseconds;
                        }
                        if (readyAt >= 0 && clock.ElapsedMilliseconds - readyAt > 2000) break;
                        Thread.Sleep(5);
                    }
                    game.WaitForExit();
                    return game.ExitCode;
                }
            }
            catch (Exception)
            {
                MessageBox.Show("启动未完成，请查看文件夹中的阶段验收清单。", "小鲸 3D 原型");
                return 3;
            }
            finally { single.ReleaseMutex(); }
        }
    }
}
