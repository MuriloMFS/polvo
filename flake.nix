{
  description = "Polvo — cliente Git visual local, no estilo do GitKraken";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = { self, nixpkgs }:
    let
      systems = [ "x86_64-linux" "aarch64-linux" ];
      forAll = f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
    in {
      packages = forAll (pkgs: rec {
        polvo = pkgs.callPackage ./nix/package.nix { };
        default = polvo;
      });
      apps = forAll (pkgs: {
        default = { type = "app"; program = "${self.packages.${pkgs.system}.polvo}/bin/polvo-app"; };
        cli = { type = "app"; program = "${self.packages.${pkgs.system}.polvo}/bin/polvo"; };
      });
    };
}
