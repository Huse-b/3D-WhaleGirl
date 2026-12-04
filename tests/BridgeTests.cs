using System;
using WhaleGirl;

internal static class BridgeTests
{
    private static int failures;
    private static void Check(bool condition, string name)
    {
        if (!condition) { failures++; Console.WriteLine("FAIL: " + name); }
    }
    public static int Main()
    {
        int pid, port; string token;
        Check(!BridgePacket.TryArguments(new string[0], out pid, out port, out token), "missing args");
        Check(!BridgePacket.TryArguments(new[] { "1", "0", new string('a',32) }, out pid, out port, out token), "invalid port");
        Check(!BridgePacket.TryArguments(new[] { "1", "1000", "not-a-token" }, out pid, out port, out token), "invalid token");
        Check(BridgePacket.TryArguments(new[] { "42", "12345", new string('a',32) }, out pid, out port, out token), "valid args");
        KeyboardActivity a = new KeyboardActivity();
        a.Left = 200; a.Right = -1; a.LeftHeld = true;
        string encoded = BridgePacket.Encode(a, token, 7, "restore", true);
        Check(encoded.Contains("\"left\":128"), "clamp burst upper bound");
        Check(encoded.Contains("\"right\":0"), "clamp lower bound");
        Check(encoded.Contains("\"seq\":7") && encoded.Contains("\"left_held\":true"), "wire state");
        Check(!encoded.Contains("virtualKey") && !encoded.Contains("keycode"), "no raw key values in protocol");
        Check(KeyboardHook.ClassifyVirtualKey('A') == KeyAction.Left, "reuse left classification");
        Check(KeyboardHook.ClassifyVirtualKey('P') == KeyAction.Right, "reuse right classification");
        Check(KeyboardHook.ClassifyVirtualKey(0x20) == KeyAction.Space, "space classification");
        Check(KeyboardHook.ClassifyVirtualKey(0xA2) == KeyAction.None, "modifier is not typing");
        Console.WriteLine("BRIDGE_TESTS failures=" + failures);
        return failures == 0 ? 0 : 1;
    }
}
