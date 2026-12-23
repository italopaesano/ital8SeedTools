# Lets a normal user read the hardware generators (R-AMB-6, D5): the user must
# belong to the groups `i8st-rng` and `tss`.
{
  users.groups.i8st-rng = { };
  services.udev.extraRules = ''
    KERNEL=="hw_random", SUBSYSTEM=="misc", GROUP="i8st-rng", MODE="0440"
  '';
  security.tpm2.enable = true;
}
