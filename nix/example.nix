# In the README too: what a live system needs, to have the program in the menu and on the desktop.
{
  programs.ital8-seed-tools = {
    enable = true;
    users = [ "nixos" ];  # who opens the program; in the images of NixOS it is « nixos »
    desktopIcon = true;
  };
}
