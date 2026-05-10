-- Neovim Configuration — Micro-like keybindings + Modern defaults
-- Gentoo Hardened / Wayland / Fish shell

-- Bootstrap lazy.nvim plugin manager
local lazypath = vim.fn.stdpath("data") .. "/lazy/lazy.nvim"
if not vim.loop.fs_stat(lazypath) then
  vim.fn.system({
    "git", "clone", "--filter=blob:none",
    "https://github.com/folke/lazy.nvim.git",
    "--branch=stable", lazypath,
  })
end
vim.opt.rtp:prepend(lazypath)

-- Load config modules
require("options")
require("keymaps")
require("sudo-save")
require("remote")
require("plugins")
require("micro-mode")
