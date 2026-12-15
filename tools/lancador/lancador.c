/* Lançador do projeto: um .exe pequeno, só para o arquivo ter ícone no Windows (um .bat não aceita).
 *
 * Não instala nada, não pede administrador e não acessa a internet. Ele só abre o que já está na pasta:
 *   - sem SCRIPT: abre o programa (.venv\Scripts\pythonw.exe -m MODULO), igual ao scripts\iniciar.bat;
 *   - com SCRIPT: abre scripts\SCRIPT numa janela do Prompt de Comando.
 * Compilado por tools/lancador/gerar.py.
 */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#include <windows.h>
#include <wchar.h>

#define WIDE2(x) L##x
#define WIDE(x) WIDE2(x)
#define MAXP 4096

static wchar_t folder[MAXP];

static BOOL exists(const wchar_t *path) {
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

static int fail(const wchar_t *text) {
    MessageBoxW(NULL, text, WIDE(NOME), MB_OK | MB_ICONWARNING);
    return 1;
}

static BOOL run(const wchar_t *program, wchar_t *command, DWORD flags) {
    STARTUPINFOW si = {0};
    PROCESS_INFORMATION pi = {0};
    si.cb = sizeof si;
    if (!CreateProcessW(program, command, NULL, NULL, FALSE, flags, NULL, folder, &si, &pi)) return FALSE;
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return TRUE;
}

static int run_script(const wchar_t *name) {
    wchar_t script[MAXP], cmd[MAXP], line[MAXP * 2];
    swprintf(script, MAXP, L"%ls\\scripts\\%ls", folder, name);
    if (!exists(script))
        return fail(L"Não encontrei a pasta \"scripts\".\n\nExtraia o ZIP inteiro antes de abrir este arquivo.");
    if (!GetSystemDirectoryW(cmd, MAXP - 16)) return 1;
    wcscat(cmd, L"\\cmd.exe");
    swprintf(line, MAXP * 2, L"cmd.exe /d /c \"\"%ls\"\"", script);
    if (!run(cmd, line, CREATE_NEW_CONSOLE)) return fail(L"O Windows não deixou abrir este arquivo.\n\nUse os arquivos da pasta \"scripts\".");
    return 0;
}

int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR c, int d) {
    (void)a; (void)b; (void)c; (void)d;
    DWORD n = GetModuleFileNameW(NULL, folder, MAXP);
    wchar_t *slash = n && n < MAXP ? wcsrchr(folder, L'\\') : NULL;
    if (!slash) return 1;
    *slash = 0;
#ifdef SCRIPT
    return run_script(WIDE(SCRIPT));
#else
    wchar_t python[MAXP], line[MAXP * 2];
    swprintf(python, MAXP, L"%ls\\.venv\\Scripts\\pythonw.exe", folder);
    if (!exists(python)) {
        if (MessageBoxW(NULL, L"Falta instalar (só na primeira vez).\n\nQuer instalar agora?", WIDE(NOME),
                        MB_YESNO | MB_ICONQUESTION) == IDYES)
            return run_script(L"instalar.bat");
        return 0;
    }
    swprintf(line, MAXP * 2, L"\"%ls\" -m %ls", python, WIDE(MODULO));
    if (!run(python, line, 0)) return fail(L"O Windows não deixou abrir o programa.\n\nUse scripts\\iniciar.bat.");
    return 0;
#endif
}
