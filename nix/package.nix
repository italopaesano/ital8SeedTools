{ lib, python3Packages, wrapGAppsHook4, gobject-introspection, gtk4, _7zz, openssl, strace, bash, commit, lockHash }:

let
  buildinfo = builtins.readFile ../src/ital8_seed_tools/buildinfo.py;
  version = lib.head (builtins.match ''.*VERSION = "([^"]+)".*'' buildinfo);
in
python3Packages.buildPythonApplication {
  pname = "ital8-seed-tools";
  inherit version;
  pyproject = true;

  src = lib.fileset.toSource {
    root = ../.;
    fileset = lib.fileset.unions [ ../pyproject.toml ../README.md ../SPEC.md ../src ../tests ../vectors ../docs ];
  };

  # The source commit and the hash of flake.lock end up in every file produced.
  postPatch = ''
    echo '${builtins.toJSON { inherit commit; flake_lock_sha256 = lockHash; }}' > src/ital8_seed_tools/_build.json
  '';

  build-system = [ python3Packages.hatchling ];
  nativeBuildInputs = [ wrapGAppsHook4 gobject-introspection ];
  buildInputs = [ gtk4 ];
  dependencies = with python3Packages; [ argon2-cffi cryptography mnemonic pillow py7zr pygobject3 pyzipper segno ];

  # One wrapper for Python and GTK together, instead of two nested ones.
  dontWrapGApps = true;
  preFixup = ''
    makeWrapperArgs+=("''${gappsWrapperArgs[@]}")
  '';

  nativeCheckInputs = [ python3Packages.pytestCheckHook _7zz openssl strace bash ];
  # Official BIP39 vectors, taken from the source of the reference implementation.
  env.BIP39_VECTORS = "${python3Packages.mnemonic.src}/vectors.json";

  pythonImportsCheck = [ "ital8_seed_tools" ];

  meta = {
    description = "Genera, protegge e recupera seed phrase BIP39 offline";
    platforms = lib.platforms.linux;
    mainProgram = "ital8-seed-tools";
  };
}
