AlmaLinux Enterprise Bare-Metal Image Build Plan & Workflow
Overview
This document outlines the workflow and configuration steps required to build a stable, error-free bare-metal installable AlmaLinux Enterprise image using a Generation 2 VM builder environment.
1. VM Provisioning Configuration
Generation: Generation 2 (UEFI enabled, Secure Boot disabled for custom kernel modules).
Storage: Dynamic 60 GB VHDX (D:\VMs\AlmaLinux-Enterprise.vhdx).
RAM & vCPUs: 16 GB DDR5 RAM, 8 vCPUs.
Serial Console: COM1 mapped to \\.\pipe\AlmaLinux-Enterprise-BareMetal-Builder-SerialPipe.
Guest Integration Services: Hyper-V Key-Value Pair Exchange, Heartbeat, Guest Service Interface enabled.
2. Kernel & Serial Console Redirection (GRUB2)
To ensure GRUB and boot tracebacks remain fully visible in terminal output:
# Add serial redirection to /etc/default/grub
GRUB_CMDLINE_LINUX="... console=tty0 console=ttyS0,115200n8"
grub2-mkconfig -o /boot/grub2/grub.cfg
3. Bare-Metal Image Extraction Commands
Inside the AlmaLinux VM environment:
# Install live media creator & virtualization utilities
sudo dnf install -y lorax livemedia-creator qemu-img hyperv-daemons
# Enable hyper-v integration daemons
sudo systemctl enable --now hypervvd hypervcpu hypervfcopyd
# Extract bare-metal raw image
sudo livemedia-creator --make-disk \
  --iso=/dev/cdrom \
  --app-name=AlmaBareMetal \
  --outputdir=/var/tmp/baremetal_out