# Encrypted config

Everything under `config/` is encrypted with [git-crypt](https://github.com/AGWA/git-crypt) (see `.gitattributes`). On GitHub the files are unreadable; in an unlocked clone they are plain text, so stow works as usual.

The key lives outside the repo at `~/.config/git-crypt/machine-setup.key`, with a copy in the password manager as base64 text (`base64 -w0 ~/.config/git-crypt/machine-setup.key`). Without it the files can't be recovered.

## New machine

Unlock **before** running stow, or stow links the encrypted files:

```bash
sudo apt install git-crypt
mkdir -p ~/.config/git-crypt
echo 'KEY_FROM_PASSWORD_MANAGER' | base64 -d > ~/.config/git-crypt/machine-setup.key
git clone git@github.com:leonmarq/machine-setup.git ~/Code/machine-setup
cd ~/Code/machine-setup
git-crypt unlock ~/.config/git-crypt/machine-setup.key
```

## Check before pushing

```bash
git-crypt status -e          # lists encrypted files
git-crypt status -f          # fixes files committed before they matched .gitattributes
```

`git-crypt status` must not show any file under `config/` as `not encrypted`, except symlinks, which git-crypt can't encrypt (only their target paths are visible).

## Good to know

- Commits before 2026-12-01 still contain `.bashrc`, `.zshrc`, `.profile`, `.gitconfig`, nvim and gh config and an older `AGENTS.md` in plain text.
- A new file is encrypted only if it matches `.gitattributes` when it is first committed. Anything outside `config/` is public.
