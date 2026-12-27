{ lib, runCommand, python3Packages, wrapGAppsHook4, gobject-introspection, gtk4, rubik, libre-baskerville, paratype-pt-serif, tt2020, makeFontsCache, writeText, desktop-file-utils, _7zz, openssl, strace, bash, commit, lockHash }:

let
  buildinfo = builtins.readFile ../src/ital8_seed_tools/base/buildinfo.py;
  version = lib.head (builtins.match ''.*VERSION = "([^"]+)".*'' buildinfo);

  # The type of themes and printed sheets, in a data folder that only this program reads: nothing gets installed.
  fonts = runCommand "ital8-seed-tools-fonts" { } ''
    mkdir -p $out/fonts
    ln -s ${rubik}/share/fonts $out/fonts/rubik
    # Not its OpenType files: in a PDF cairo cuts some of their letters in half (seen on 2026-12-27, « l » and « n »).
    ln -s ${libre-baskerville}/share/fonts/truetype $out/fonts/libre-baskerville
    # The one above has no Cyrillic letters.
    ln -s ${paratype-pt-serif}/share/fonts/truetype $out/fonts/pt-serif
    # Of the typewriter only the face in use: the whole family takes almost 300 MB.
    install -Dm444 ${tt2020}/share/fonts/truetype/TT2020StyleE-Regular.ttf -t $out/fonts/tt2020
  '';

  # The fonts of the system, and the catalogue of ours already made: the program never writes one (R-AMB-3),
  # and without it Fontconfig complains on the terminal, once for each folder.
  fontsConf = writeText "ital8-seed-tools-fonts.conf" ''
    <?xml version="1.0"?>
    <!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">
    <fontconfig>
      <include ignore_missing="yes">/etc/fonts/fonts.conf</include>
      <dir>${fonts}/fonts</dir>
      <cachedir>${makeFontsCache { fontDirectories = [ "${fonts}/fonts" ]; }}</cachedir>
    </fontconfig>
  '';

  ours = with python3Packages; [ argon2-cffi cryptography mnemonic pillow py7zr pygobject3 pyzipper segno ];
in
python3Packages.buildPythonApplication {
  pname = "ital8-seed-tools";
  inherit version;
  pyproject = true;

  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [ ../pyproject.toml ../LICENSE ../README.md ../SPEC.md ../HOW-TO-VERIFY.md ../src ../tests ../vectors ../docs ../share ];
  };

  # The source commit and the hash of flake.lock end up in every file produced.
  postPatch = ''
    echo '${builtins.toJSON { inherit commit; flake_lock_sha256 = lockHash; }}' > src/ital8_seed_tools/base/_build.json
  '';

  build-system = [ python3Packages.hatchling ];
  nativeBuildInputs = [ wrapGAppsHook4 gobject-introspection desktop-file-utils ];
  buildInputs = [ gtk4 ];
  dependencies = ours;

  # Entry in the menu of the desktop, with its icon.
  postInstall = ''
    cp -r share/. $out/share/
    desktop-file-validate $out/share/applications/*.desktop
  '';

  # One wrapper for Python and GTK together, instead of two nested ones.
  dontWrapGApps = true;
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}" --set I8ST_FONTS ${fonts} --set I8ST_FONTS_CONF ${fontsConf})
  '';

  nativeCheckInputs = [ python3Packages.pytestCheckHook python3Packages.pytest-xdist python3Packages.hypothesis _7zz openssl strace bash ];
  # A few at a time: with all the processors a computer with little memory would not make it.
  dontUsePytestXdist = true;
  pytestFlags = [ "-n" "6" ];
  # Official BIP39 vectors, taken from the source of the reference implementation.
  env.BIP39_VECTORS = "${python3Packages.mnemonic.src}/vectors.json";

  pythonImportsCheck = [ "ital8_seed_tools" ];
  passthru = {
    inherit fonts fontsConf;
    # What docs/LIBRERIE.md says, for people, of each version: see dev/librerie.py.
    libraries = lib.listToAttrs (map (library: lib.nameValuePair library.pname library.version) ours) // {
      python = python3Packages.python.version;
      gtk4 = gtk4.version;
      "7zz" = _7zz.version;
      openssl = openssl.version;
    };
  };

  meta = {
    description = "Genera, protegge e recupera seed phrase BIP39 offline";
    license = lib.licenses.gpl3Only;
    platforms = lib.platforms.linux;
    mainProgram = "ital8-seed-tools";
  };
}
