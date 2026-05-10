-- Core editor options

local o = vim.opt

-- Line numbers
o.number = true
o.relativenumber = true

-- Indentation
o.tabstop = 4
o.shiftwidth = 4
o.softtabstop = 4
o.expandtab = true
o.smartindent = true
o.autoindent = true

-- Search
o.ignorecase = true
o.smartcase = true
o.hlsearch = true
o.incsearch = true

-- Visual
o.termguicolors = true
o.cursorline = true
o.signcolumn = "yes"
o.showmode = false
o.wrap = true
o.linebreak = true
o.scrolloff = 8
o.sidescrolloff = 8
o.pumheight = 10

-- Behavior
o.mouse = "a"
o.clipboard = "unnamedplus"
o.undofile = true
o.undodir = vim.fn.stdpath("state") .. "/undo"
o.swapfile = false
o.backup = false
o.writebackup = false
o.updatetime = 250
o.timeoutlen = 300
o.splitright = true
o.splitbelow = true
o.confirm = true

-- Wayland clipboard provider (wl-copy/wl-paste)
if vim.env.WAYLAND_DISPLAY then
  vim.g.clipboard = {
    name = "wl-clipboard",
    copy = {
      ["+"] = "wl-copy",
      ["*"] = "wl-copy",
    },
    paste = {
      ["+"] = "wl-paste --no-newline",
      ["*"] = "wl-paste --no-newline",
    },
    cache_enabled = true,
  }
end

-- Keep netrw enabled for built-in remote editing via scp:// and similar URLs.
