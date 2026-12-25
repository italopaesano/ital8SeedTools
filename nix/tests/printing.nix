# A recipe really printed, through the printing system, by a printer that makes PDF files.
{ pkgs, package }:

let
  python = pkgs.python3.withPackages (_: [ (pkgs.python3Packages.toPythonModule package) ]);
in
pkgs.testers.runNixOSTest {
  name = "ital8-seed-tools-printing";

  nodes.machine = {
    users.users.anna.isNormalUser = true;
    i18n.defaultLocale = "it_IT.UTF-8";
    services.printing = { enable = true; cups-pdf.enable = true; };
    virtualisation.memorySize = 2048;
    fonts.packages = [ pkgs.dejavu_fonts ];
    environment.systemPackages = [ python package pkgs.xvfb-run pkgs.xdotool pkgs.imagemagick pkgs.poppler-utils ];
    environment.variables = {
      I8ST_FONTS = package.fonts;
      GI_TYPELIB_PATH = pkgs.lib.makeSearchPath "lib/girepository-1.0" (map pkgs.lib.getLib [
        pkgs.gtk4 pkgs.glib pkgs.gobject-introspection pkgs.pango pkgs.graphene pkgs.gdk-pixbuf pkgs.harfbuzz
      ]);
    };
  };

  testScript = ''
    machine.wait_for_unit("multi-user.target")
    machine.wait_until_succeeds("lpstat -v | grep cups-pdf", timeout=60)
    queue = machine.succeed("lpstat -e").split()[0]
    print("LEVEL queue:", queue)
    machine.succeed("cp -r ${../../tests} /home/anna/tests && chown -R anna /home/anna/tests")
    print(machine.succeed(f"su - anna -c 'cd /home/anna && mkdir shots && I8ST_QUEUE={queue} xvfb-run -s \"-screen 0 1100x820x24\" "
                          "python tests/gui_scenarios.py really_printed shots 2>&1'"))
    for number in range(int(machine.succeed("ls /home/anna/shots | wc -l"))):
        machine.copy_from_machine("/home/anna/shots/" + machine.succeed(f"ls /home/anna/shots | sed -n {number + 1}p").strip())

    with subtest("started from a terminal, the program has nothing to complain about"):
        # `xvfb-run` brings its own fonts: a real screen does not.
        said = machine.succeed("su - anna -c 'xvfb-run env -u FONTCONFIG_FILE -u I8ST_FONTS timeout 8 ital8-seed-tools 2>&1' || true")
        assert "ontconfig" not in said and "Traceback" not in said, said

    with subtest("the queue remembers a name that says nothing, but it keeps a copy: the page of the program says so"):
        machine.succeed("ls /var/spool/cups/d*")
        machine.wait_until_succeeds("ls /var/spool/cups/c*", timeout=90)  # written with a delay
        machine.succeed("grep -a Foglio /var/spool/cups/c*")
        machine.fail("grep -a -i -E 'mappa|ricetta|backup' /var/spool/cups/c*")

    with subtest("the sheet comes out on the paper that was chosen"):
        machine.wait_until_succeeds("ls /var/spool/cups-pdf-*/users/anna/*.pdf", timeout=60)
        [sheet] = machine.succeed("ls /var/spool/cups-pdf-*/users/anna/*.pdf").split()
        details = machine.succeed(f"pdfinfo {sheet}")
        print(details)
        assert "Pages:           2" in details, details
        machine.succeed(f"pdftoppm -r 60 -png {sheet} /tmp/stampato")
        for number in (1, 2):
            machine.copy_from_machine(f"/tmp/stampato-{number}.png")
        print(machine.succeed(f"pdftotext -layout {sheet} -"))
  '';
}
