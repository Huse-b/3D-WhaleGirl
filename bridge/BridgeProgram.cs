using System;
using System.Diagnostics;
using System.Drawing;
using System.Net;
using System.Net.Sockets;
using System.Text;
using System.Windows.Forms;

namespace WhaleGirl
{
    internal sealed class HotkeyWindow : NativeWindow, IDisposable
    {
        internal Action<int> Pressed;
        internal int Registered;
        internal HotkeyWindow()
        {
            CreateHandle(new CreateParams());
            int[] keys = { 'P', 'C', 'R', 'Q' };
            for (int i = 0; i < keys.Length; i++)
                if (NativeMethods.RegisterHotKey(Handle, i + 1,
                    NativeMethods.MOD_CONTROL | NativeMethods.MOD_ALT | NativeMethods.MOD_NOREPEAT, (uint)keys[i]))
                    Registered++;
        }
        protected override void WndProc(ref Message message)
        {
            if (message.Msg == NativeMethods.WM_HOTKEY && Pressed != null) Pressed(message.WParam.ToInt32());
            base.WndProc(ref message);
        }
        public void Dispose()
        {
            for (int i = 1; i <= 4; i++) NativeMethods.UnregisterHotKey(Handle, i);
            DestroyHandle();
        }
    }

    internal sealed class BridgeContext : ApplicationContext
    {
        private readonly Process parent;
        private readonly UdpClient udp;
        private readonly IPEndPoint destination;
        private readonly string token;
        private readonly KeyboardHook hook = new KeyboardHook();
        private readonly Timer timer = new Timer();
        private readonly NotifyIcon tray = new NotifyIcon();
        private readonly HotkeyWindow hotkeys = new HotkeyWindow();
        private readonly ToolStripMenuItem pause = new ToolStripMenuItem("暂停输入反馈  Ctrl+Alt+P");
        private readonly ToolStripMenuItem pass = new ToolStripMenuItem("鼠标穿透  Ctrl+Alt+C");
        private int seq;
        private bool closing;

        internal BridgeContext(int parentId, int port, string sessionToken)
        {
            parent = Process.GetProcessById(parentId);
            destination = new IPEndPoint(IPAddress.Loopback, port);
            udp = new UdpClient(new IPEndPoint(IPAddress.Loopback, 0));
            udp.Client.Blocking = false;
            token = sessionToken;
            int error;
            bool installed = hook.Install(out error);
            var menu = new ContextMenuStrip();
            var heading = new ToolStripMenuItem("小鲸实时 3D 原型") { Enabled = false };
            menu.Items.Add(heading);
            menu.Items.Add(pause);
            menu.Items.Add(pass);
            menu.Items.Add("恢复窗口  Ctrl+Alt+R", null, delegate { Send("restore"); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add("退出  Ctrl+Alt+Q", null, delegate { QuitParent(); });
            pause.Click += delegate { Send("pause"); };
            pass.Click += delegate { Send("passthrough"); };
            hotkeys.Pressed += delegate(int id) {
                if (id == 1) Send("pause");
                else if (id == 2) Send("passthrough");
                else if (id == 3) Send("restore");
                else if (id == 4) QuitParent();
            };
            tray.Icon = SystemIcons.Information;
            tray.Text = "小鲸3D原型：双击恢复窗口";
            tray.ContextMenuStrip = menu;
            tray.DoubleClick += delegate { Send("restore"); };
            tray.Visible = true;
            if (!installed || hotkeys.Registered < 4)
            {
                tray.BalloonTipTitle = "小鲸 3D 原型";
                tray.BalloonTipText = !installed
                    ? "键盘钩子安装失败（" + error + "），仍可查看模型并使用托盘。"
                    : "部分快捷键已被占用，请使用本托盘菜单恢复或退出。";
                tray.ShowBalloonTip(5000);
            }
            timer.Interval = 33;
            timer.Tick += Tick;
            timer.Start();
            Send("");
        }

        private void Send(string command)
        {
            if (closing) return;
            KeyboardActivity a = hook.Consume();
            string json = BridgePacket.Encode(a, token, ++seq, command, hook.Installed);
            byte[] data = Encoding.UTF8.GetBytes(json);
            try { udp.Send(data, data.Length, destination); }
            catch (SocketException) { }
        }

        private void Tick(object sender, EventArgs args)
        {
            try
            {
                if (parent.HasExited) { ExitThread(); return; }
                while (udp.Available > 0)
                {
                    IPEndPoint remote = new IPEndPoint(IPAddress.Any, 0);
                    byte[] data = udp.Receive(ref remote);
                    if (!remote.Address.Equals(IPAddress.Loopback) || remote.Port != destination.Port || data.Length > 128) continue;
                    string[] values = Encoding.UTF8.GetString(data).Split('|');
                    if (values.Length != 4 || values[0] != "STATE" || values[1] != token) continue;
                    if ((values[2] != "0" && values[2] != "1") || (values[3] != "0" && values[3] != "1")) continue;
                    bool paused = values[2] == "1";
                    if (pause.Checked != paused)
                    {
                        if (!paused) hook.ResetState();
                        hook.Enabled = !paused;
                    }
                    pause.Checked = paused;
                    pass.Checked = values[3] == "1";
                }
                hook.RecoverPressedKeys();
                Send("");
            }
            catch (InvalidOperationException) { ExitThread(); }
            catch (SocketException) { }
        }

        private void QuitParent()
        {
            Send("quit");
            try { parent.CloseMainWindow(); } catch (InvalidOperationException) { }
            ExitThread();
        }

        protected override void ExitThreadCore()
        {
            if (closing) return;
            closing = true;
            timer.Stop();
            hook.Dispose();
            hotkeys.Dispose();
            udp.Close();
            tray.Visible = false;
            tray.Dispose();
            timer.Dispose();
            parent.Dispose();
            base.ExitThreadCore();
        }
    }

    internal static class BridgeProgram
    {
        [STAThread]
        private static int Main(string[] args)
        {
            int parent, port; string token;
            if (!BridgePacket.TryArguments(args, out parent, out port, out token)) return 2;
            Application.EnableVisualStyles();
            NativeMethods.EnableDpiAwareness();
            try { Application.Run(new BridgeContext(parent, port, token)); return 0; }
            catch (ArgumentException) { return 3; }
            catch (System.ComponentModel.Win32Exception) { return 4; }
        }
    }
}
