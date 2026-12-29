/* Stands in for Windows' dinput.dll on the test machine, beside the emulators there and nowhere else.
 * Under that machine's background account the real DirectInputCreate damages the heap and ends the program, whoever
 * calls it. This one says there is no DirectInput, and Mednafen goes on without joysticks: tests press buttons by
 * script. Build (WSL): x86_64-w64-mingw32-gcc -O2 -s -shared -nostdlib -Wl,-e,0 -o dinput.dll dinput.c dinput.def */
__declspec(dllexport) long __stdcall DirectInputCreateW(void *instance, unsigned long version, void **out, void *outer)
{
 (void)instance; (void)version; (void)outer;
 if(out)
  *out = 0;
 return (long)0x80004005; /* E_FAIL */
}
