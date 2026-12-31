@echo off
rem WrathOS launcher for Windows.   run.bat [--net] [--admin] [--bare]
rem Install QEMU first: winget install SoftwareFreedomConservancy.QEMU   (and add it to PATH)
rem Same kernel parameters as run.sh. Exit QEMU: Ctrl+A then X.
cd /d "%~dp0"
where qemu-system-aarch64 >nul 2>nul
if errorlevel 1 (
  echo qemu-system-aarch64 not found. Install QEMU and add it to PATH.
  exit /b 1
)
set "NIC=-nic none"
set "X="
:args
if "%~1"=="" goto go
if "%~1"=="--net" goto opt_net
if "%~1"=="--admin" goto opt_admin
if "%~1"=="--christmas" goto opt_christmas
if "%~1"=="--bare" goto opt_bare
echo unknown option: %~1
echo usage: run.bat [--net] [--admin] [--christmas] [--bare]
exit /b 2
:opt_net
set "NIC=-nic user"
set "X=%X% net=on"
shift
goto args
:opt_admin
set "X=%X% admin"
shift
goto args
:opt_christmas
set "X=%X% theme=christmas"
shift
goto args
:opt_bare
qemu-system-aarch64 -M virt -cpu cortex-a72 -m 256 -nographic -kernel bare\wrath-core.elf
exit /b %errorlevel%
:go
qemu-system-aarch64 -M virt,gic-version=3 -cpu cortex-a72 -m 512 -nographic %NIC% -kernel Image -initrd initramfs.cpio.gz -append "console=ttyAMA0 quiet loglevel=0 init_on_free=1 slab_nomerge randomize_kstack_offset=on TERM=xterm-256color%X%"
