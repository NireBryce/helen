{
  # For work on helen itself. A repository that uses helen needs none of this.
  #
  # Refer to this flake as `path:<checkout>/nix`. helen's git repository uses sha256, and Nix
  # 2.35.6 cannot open such a repository, so a reference that goes through git fails (seen
  # 2026-12-31). A `path:` reference copies only this folder.
  description = "helen: generic agent skills, and the tools that check them";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
  # scripts/factcheck.sh runs this. It has to be the commit that .github/workflows/check.yml
  # installs, and tests/test_factcheck.py compares the two.
  inputs.factcheck.url = "github:NireBryce/factcheck/v0.4.0";
  inputs.factcheck.inputs.nixpkgs.follows = "nixpkgs";

  outputs =
    { nixpkgs, factcheck, ... }:
    let
      systems = [
        "x86_64-linux"
        "aarch64-linux"
        "x86_64-darwin"
        "aarch64-darwin"
      ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f system nixpkgs.legacyPackages.${system});
    in
    {
      packages = forAll (system: _: { factcheck = factcheck.packages.${system}.default; });

      devShells = forAll (system: pkgs: {
        default = pkgs.mkShell {
          packages = [
            factcheck.packages.${system}.default
            pkgs.git
            pkgs.python3
          ];
        };
      });
    };
}
