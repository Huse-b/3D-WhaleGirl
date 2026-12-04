using System;
using System.Globalization;
using System.Text;

namespace WhaleGirl
{
    internal static class BridgePacket
    {
        internal static bool TryArguments(string[] args, out int parent, out int port, out string token)
        {
            parent = port = 0; token = "";
            if (args.Length != 3 || !Int32.TryParse(args[0], out parent) || parent <= 0
                || !Int32.TryParse(args[1], out port) || port <= 0 || port > 65535
                || args[2].Length != 32) return false;
            foreach (char c in args[2]) if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) return false;
            token = args[2]; return true;
        }

        private static int Count(int n) { return Math.Max(0, Math.Min(128, n)); }
        private static string Bool(bool value) { return value ? "true" : "false"; }

        internal static string Encode(KeyboardActivity a, string token, int seq, string command, bool hook)
        {
            if (command != "" && command != "pause" && command != "passthrough"
                && command != "restore" && command != "quit") throw new ArgumentException("Invalid command");
            return String.Format(CultureInfo.InvariantCulture,
                "{{\"v\":1,\"token\":\"{0}\",\"seq\":{1},\"left\":{2},\"right\":{3},\"space\":{4},\"enter\":{5},\"quiet_left\":{6},\"quiet_right\":{7},\"left_held\":{8},\"right_held\":{9},\"command\":\"{10}\",\"hook\":{11}}}",
                token, seq, Count(a.Left), Count(a.Right), Count(a.Space), Count(a.Enter),
                Count(a.QuietLeft), Count(a.QuietRight), Bool(a.LeftHeld), Bool(a.RightHeld), command, Bool(hook));
        }
    }
}
