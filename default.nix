# Sem flakes:  nix-env -f . -i polvo   (ou nix-build)
{ pkgs ? import <nixpkgs> { } }:
pkgs.callPackage ./nix/package.nix { }
