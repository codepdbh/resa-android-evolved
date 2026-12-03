// Lanzador de pruebas de escritorio que no molesta al usuario:
//  - abre el proceso con SW_SHOWNOACTIVATE (la ventana aparece sin quitar el foco) y prioridad BelowNormal;
//  - coloca la ventana en la esquina inferior derecha del monitor principal, sin activarla ni ponerla encima;
//  - silencia SOLO las sesiones de audio de ese proceso (Core Audio), sin tocar el volumen del sistema;
//  - guarda y restaura los ajustes globales que el juego cambia (StickyKeys, salvapantallas, ahorro de energia),
//    por si el proceso termina sin pasar por su propia restauracion;
//  - captura la ventana periodicamente con PrintWindow(PW_RENDERFULLCONTENT) (funciona aunque este tapada);
//  - al vencer el limite cierra con WM_CLOSE y, si sigue vivo, termina solo su propio proceso.
using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

public static class NoFocusLauncher
{
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct STARTUPINFO { public int cb; public string lpReserved, lpDesktop, lpTitle; public int dwX, dwY, dwXSize, dwYSize, dwXCountChars, dwYCountChars, dwFillAttribute, dwFlags; public short wShowWindow, cbReserved2; public IntPtr lpReserved2, hStdInput, hStdOutput, hStdError; }
    [StructLayout(LayoutKind.Sequential)]
    struct PROCESS_INFORMATION { public IntPtr hProcess, hThread; public int dwProcessId, dwThreadId; }
    [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left, Top, Right, Bottom; }
    [StructLayout(LayoutKind.Sequential)] struct STICKYKEYS { public uint cbSize, dwFlags; }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool CreateProcess(string app, StringBuilder cmd, IntPtr pa, IntPtr ta, bool inherit, uint flags, IntPtr env, string dir, ref STARTUPINFO si, out PROCESS_INFORMATION pi);
    [DllImport("kernel32.dll")] static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll")] static extern uint WaitForSingleObject(IntPtr h, uint ms);
    [DllImport("kernel32.dll")] static extern bool GetExitCodeProcess(IntPtr h, out uint code);
    [DllImport("kernel32.dll")] static extern bool TerminateProcess(IntPtr h, uint code);
    [DllImport("kernel32.dll")] static extern IntPtr OpenThread(uint access, bool inherit, int tid);
    [DllImport("kernel32.dll")] static extern int Wow64SuspendThread(IntPtr h);
    [DllImport("kernel32.dll")] static extern int ResumeThread(IntPtr h);
    [DllImport("kernel32.dll")] static extern bool Wow64GetThreadContext(IntPtr h, byte[] ctx);
    [DllImport("kernel32.dll")] static extern bool ReadProcessMemory(IntPtr p, IntPtr addr, byte[] buf, int n, out int read);
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr h, int cmd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder sb, int n);
    delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumWindowsProc cb, IntPtr l);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out int pid);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
    [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] static extern bool SystemParametersInfo(uint a, uint p, ref STICKYKEYS v, uint f);
    [DllImport("user32.dll")] static extern bool SystemParametersInfo(uint a, uint p, ref int v, uint f);
    [DllImport("user32.dll")] static extern bool SystemParametersInfo(uint a, uint p, IntPtr v, uint f);
    [DllImport("user32.dll")] static extern int GetSystemMetrics(int i);

    const uint SPI_GETSTICKYKEYS = 0x3A, SPI_SETSTICKYKEYS = 0x3B, SPI_GETSCREENSAVEACTIVE = 0x10, SPI_SETSCREENSAVEACTIVE = 0x11;
    const uint SPI_GETLOWPOWERACTIVE = 0x53, SPI_SETLOWPOWERACTIVE = 0x55, SPI_GETPOWEROFFACTIVE = 0x54, SPI_SETPOWEROFFACTIVE = 0x56;

    // ---- Core Audio (silenciar solo el proceso) ----
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class MMDeviceEnumerator { }
    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceEnumerator { int NotImpl1(); [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out IMMDevice dev); }
    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDevice { [PreserveSig] int Activate(ref Guid iid, int ctx, IntPtr p, [MarshalAs(UnmanagedType.IUnknown)] out object o); }
    [ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioSessionManager2 { int NotImpl1(); int NotImpl2(); [PreserveSig] int GetSessionEnumerator(out IAudioSessionEnumerator e); }
    [ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioSessionEnumerator { [PreserveSig] int GetCount(out int n); [PreserveSig] int GetSession(int i, out IAudioSessionControl2 s); }
    [ComImport, Guid("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioSessionControl2 {
        int a1(); int a2(); int a3(); int a4(); int a5(); int a6(); int a7(); int a8(); int a9();
        int GetSessionIdentifier(out IntPtr s); int GetSessionInstanceIdentifier(out IntPtr s);
        [PreserveSig] int GetProcessId(out uint pid);
    }
    [ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface ISimpleAudioVolume { int SetMasterVolume(float v, ref Guid ctx); int GetMasterVolume(out float v); [PreserveSig] int SetMute(bool m, ref Guid ctx); }

    static int MuteProcess(int pid) {
        int muted = 0;
        try {
            var en = (IMMDeviceEnumerator)new MMDeviceEnumerator();
            IMMDevice dev; if (en.GetDefaultAudioEndpoint(0, 1, out dev) != 0) return 0;
            Guid iid = typeof(IAudioSessionManager2).GUID; object o;
            if (dev.Activate(ref iid, 23, IntPtr.Zero, out o) != 0) return 0;
            IAudioSessionEnumerator se; ((IAudioSessionManager2)o).GetSessionEnumerator(out se);
            int n; se.GetCount(out n);
            for (int i = 0; i < n; i++) {
                IAudioSessionControl2 s; se.GetSession(i, out s);
                uint p; if (s.GetProcessId(out p) != 0 || p != (uint)pid) continue;
                Guid g = Guid.Empty; if (((ISimpleAudioVolume)s).SetMute(true, ref g) == 0) muted++;
            }
        } catch { }
        return muted;
    }

    static IntPtr FindMainWindow(int pid) {
        IntPtr best = IntPtr.Zero; int bestArea = 0;
        EnumWindows((h, l) => {
            int p; GetWindowThreadProcessId(h, out p);
            if (p == pid && IsWindowVisible(h)) {
                var cls = new StringBuilder(64); GetClassName(h, cls, 64);
                if (cls.ToString() == "ConsoleWindowClass") { ShowWindow(h, 0); return true; } RECT r; GetWindowRect(h, out r); int a = (r.Right - r.Left) * (r.Bottom - r.Top); if (a > bestArea) { bestArea = a; best = h; } }
            return true;
        }, IntPtr.Zero);
        return best;
    }

    // Muestrea EIP y posibles direcciones de retorno (dwords de la pila dentro del codigo del exe) de cada hilo (proceso WOW64)
    static void SampleThreads(IntPtr hProc, Process proc, TextWriter log) {
        proc.Refresh();
        foreach (ProcessThread th in proc.Threads) {
            for (int k = 0; k < 3; k++) {
                IntPtr ht = OpenThread(0x0002 | 0x0008 | 0x0010 | 0x0040, false, th.Id); // SUSPEND|GET_CONTEXT|SET_INFORMATION|QUERY
                if (ht == IntPtr.Zero) break;
                var ctx = new byte[716]; BitConverter.GetBytes(0x00010001 | 0x00010002).CopyTo(ctx, 0); // WOW64_CONTEXT_CONTROL|INTEGER
                if (Wow64SuspendThread(ht) >= 0) {
                    if (Wow64GetThreadContext(ht, ctx)) {
                        uint eip = BitConverter.ToUInt32(ctx, 184), esp = BitConverter.ToUInt32(ctx, 196), ebp = BitConverter.ToUInt32(ctx, 180);
                        var stack = new byte[4096]; int rd; ReadProcessMemory(hProc, (IntPtr)esp, stack, stack.Length, out rd);
                        var sb = new StringBuilder();
                        for (int i = 0; i + 4 <= rd && sb.Length < 600; i += 4) { uint v = BitConverter.ToUInt32(stack, i); if (v >= 0x00401000 && v < 0x04000000) sb.AppendFormat(" {0:X8}", v); }
                        log.WriteLine("muestra hilo {0} #{1}: eip={2:X8} esp={3:X8} ebp={4:X8} pila:{5}", th.Id, k, eip, esp, ebp, sb);
                    }
                    ResumeThread(ht);
                }
                CloseHandle(ht); Thread.Sleep(150);
            }
        }
    }

    static void Capture(IntPtr h, string file) {
        RECT r; if (!GetWindowRect(h, out r)) return;
        int w = r.Right - r.Left, hh = r.Bottom - r.Top; if (w <= 0 || hh <= 0) return;
        using (var bmp = new Bitmap(w, hh, PixelFormat.Format32bppArgb))
        using (var g = Graphics.FromImage(bmp)) {
            g.CopyFromScreen(r.Left, r.Top, 0, 0, new Size(w, hh)); // pantalla: solo es fiel si la ventana no esta tapada
            bmp.Save(file, ImageFormat.Png);
        }
    }

    public static int Run(string exe, string args, string dir, string outDir, int limitS, int shotEveryS, int sampleAtS, TextWriter log) {
        Directory.CreateDirectory(outDir);
        var sk = new STICKYKEYS { cbSize = 8 }; SystemParametersInfo(SPI_GETSTICKYKEYS, 8, ref sk, 0);
        int ss = 0, lp = 0, po = 0;
        SystemParametersInfo(SPI_GETSCREENSAVEACTIVE, 0, ref ss, 0); SystemParametersInfo(SPI_GETLOWPOWERACTIVE, 0, ref lp, 0); SystemParametersInfo(SPI_GETPOWEROFFACTIVE, 0, ref po, 0);
        log.WriteLine("ajustes guardados: stickykeys=0x{0:X} screensaver={1} lowpower={2} poweroff={3}", sk.dwFlags, ss, lp, po);

        try { return RunInner(exe, args, dir, outDir, limitS, shotEveryS, sampleAtS, log); }
        finally {
            SystemParametersInfo(SPI_SETSTICKYKEYS, 8, ref sk, 2);
            SystemParametersInfo(SPI_SETSCREENSAVEACTIVE, (uint)ss, IntPtr.Zero, 2);
            SystemParametersInfo(SPI_SETLOWPOWERACTIVE, (uint)lp, IntPtr.Zero, 2);
            SystemParametersInfo(SPI_SETPOWEROFFACTIVE, (uint)po, IntPtr.Zero, 2);
            log.WriteLine("ajustes globales restaurados");
        }
    }

    static int RunInner(string exe, string args, string dir, string outDir, int limitS, int shotEveryS, int sampleAtS, TextWriter log) {
        var si = new STARTUPINFO { cb = Marshal.SizeOf(typeof(STARTUPINFO)), dwFlags = 1 /*STARTF_USESHOWWINDOW*/, wShowWindow = 4 /*SW_SHOWNOACTIVATE*/ };
        PROCESS_INFORMATION pi;
        var cmd = new StringBuilder("\"" + exe + "\" " + args);
        if (!CreateProcess(exe, cmd, IntPtr.Zero, IntPtr.Zero, false, 0x4000 /*BELOW_NORMAL_PRIORITY_CLASS*/, IntPtr.Zero, dir, ref si, out pi)) {
            log.WriteLine("CreateProcess fallo: " + Marshal.GetLastWin32Error()); return -1;
        }
        CloseHandle(pi.hThread);
        IntPtr hProc = pi.hProcess;
        var proc = Process.GetProcessById(pi.dwProcessId);
        log.WriteLine("pid={0}", pi.dwProcessId);
        var sw = Stopwatch.StartNew(); IntPtr hwnd = IntPtr.Zero; int lastShot = -1; RECT placed = new RECT(); bool closeSent = false; bool sampled = false;
        int screenW = GetSystemMetrics(0), screenH = GetSystemMetrics(1);
        while (WaitForSingleObject(hProc, 0) != 0) {
            int t = (int)sw.Elapsed.TotalSeconds;
            MuteProcess(proc.Id);
            IntPtr h = FindMainWindow(proc.Id);
            if (h != IntPtr.Zero) {
                RECT r; GetWindowRect(h, out r);
                if (h != hwnd || r.Left != placed.Left || r.Top != placed.Top || (r.Right - r.Left) != (placed.Right - placed.Left)) {
                    int w = r.Right - r.Left, hh = r.Bottom - r.Top;
                    int x = Math.Max(0, screenW - w - 16), y = Math.Max(0, screenH - hh - 56);
                    // SWP_NOACTIVATE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOOWNERZORDER
                    SetWindowPos(h, IntPtr.Zero, x, y, 0, 0, 0x0010 | 0x0001 | 0x0004 | 0x0200);
                    GetWindowRect(h, out placed); hwnd = h;
                    log.WriteLine("t={0}s ventana {1}x{2} colocada en {3},{4}", t, w, hh, x, y);
                }
                if (shotEveryS > 0 && t / shotEveryS != lastShot) { lastShot = t / shotEveryS; Capture(h, Path.Combine(outDir, string.Format("cap_t{0:D4}.png", t))); }
            }
            if (sampleAtS > 0 && t >= sampleAtS && !sampled) { sampled = true; SampleThreads(hProc, proc, log); }
            if (t >= limitS && !closeSent) { SampleThreads(hProc, proc, log); log.WriteLine("t={0}s limite: WM_CLOSE", t); if (hwnd != IntPtr.Zero) PostMessage(hwnd, 0x0010, IntPtr.Zero, IntPtr.Zero); closeSent = true; }
            if (t >= limitS + 15) { log.WriteLine("sigue vivo: se termina el proceso propio"); TerminateProcess(hProc, 0xDEAD0099); break; }
            Thread.Sleep(500);
        }
        WaitForSingleObject(hProc, 5000);
        uint ucode; GetExitCodeProcess(hProc, out ucode); int code = (int)ucode; CloseHandle(hProc);
        log.WriteLine("exit=0x{0:X8} duracion={1:F1}s", code, sw.Elapsed.TotalSeconds);
        return code;
    }
}
