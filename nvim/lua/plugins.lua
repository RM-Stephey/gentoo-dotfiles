-- Plugin setup via lazy.nvim

require("lazy").setup({

  -- ── Treesitter: parser management ──
  -- nvim 0.11+ has built-in highlight/indent; this plugin manages parser installs.
  -- Run :TSInstall go (etc.) to add parsers. :TSUpdate to update all.
  {
    "nvim-treesitter/nvim-treesitter",
    build = ":TSUpdate",
    lazy = false,
    config = function()
      require("nvim-treesitter").setup()

      -- Enable built-in treesitter highlight for any buffer that has a parser
      vim.api.nvim_create_autocmd("FileType", {
        callback = function()
          pcall(vim.treesitter.start)
        end,
      })
    end,
  },

  -- ── File tree (neo-tree) ──
  {
    "nvim-neo-tree/neo-tree.nvim",
    branch = "v3.x",
    dependencies = {
      "nvim-lua/plenary.nvim",
      "nvim-tree/nvim-web-devicons",
      "MunifTanjim/nui.nvim",
    },
    cmd = "Neotree",
    keys = {
      { "<F2>", "<cmd>Neotree toggle<cr>", mode = { "n", "i", "v" }, desc = "Toggle file tree" },
    },
    config = function()
      require("neo-tree").setup({
        close_if_last_window = true,
        popup_border_style = "rounded",
        filesystem = {
          follow_current_file = { enabled = true },
          use_libuv_file_watcher = true,
          filtered_items = {
            hide_dotfiles = false,
            hide_gitignored = false,
          },
        },
        window = {
          width = 30,
          mappings = {
            ["<space>"] = "toggle_node",
            ["<cr>"] = "open",
            ["s"] = "open_split",
            ["v"] = "open_vsplit",
            ["t"] = "open_tabnew",
            ["a"] = { "add", config = { show_path = "relative" } },
            ["d"] = "delete",
            ["r"] = "rename",
            ["c"] = "copy",
            ["m"] = "move",
            ["q"] = "close_window",
            ["R"] = "refresh",
          },
        },
        default_component_configs = {
          indent = { padding = 1 },
          icon = {
            folder_closed = "",
            folder_open = "",
            folder_empty = "",
          },
          git_status = {
            symbols = {
              added = "✚",
              modified = "",
              deleted = "✖",
              renamed = "󰁕",
              untracked = "",
              ignored = "",
              staged = "",
              conflict = "",
            },
          },
        },
      })
    end,
  },

  -- ── Buffer tabs (bufferline) ──
  {
    "akinsho/bufferline.nvim",
    version = "*",
    dependencies = { "nvim-tree/nvim-web-devicons" },
    lazy = false,
    config = function()
      require("bufferline").setup({
        options = {
          mode = "buffers",
          separator_style = "slant",
          show_close_icon = false,
          show_buffer_close_icons = true,
          diagnostics = "nvim_lsp",
          always_show_bufferline = true,
          offsets = {
            {
              filetype = "neo-tree",
              text = " Files",
              highlight = "Directory",
              separator = true,
            },
          },
        },
      })
    end,
  },

  -- ── LSP: language server support ──
  {
    "neovim/nvim-lspconfig",
    event = { "BufReadPre", "BufNewFile" },
    dependencies = {
      "hrsh7th/nvim-cmp",
      "hrsh7th/cmp-nvim-lsp",
      "hrsh7th/cmp-buffer",
      "hrsh7th/cmp-path",
      "L3MON4D3/LuaSnip",
      "saadparwaiz1/cmp_luasnip",
      "rafamadriz/friendly-snippets",
    },
    config = function()
      require("lsp")
    end,
  },

  -- ── Debug Adapter Protocol (DAP) ──
  {
    "mfussenegger/nvim-dap",
    dependencies = {
      "rcarriga/nvim-dap-ui",
      "nvim-neotest/nvim-nio",
      "leoluz/nvim-dap-go",
      "theHamsta/nvim-dap-virtual-text",
    },
    keys = {
      { "<F5>", desc = "Debug: Start/Continue" },
      { "<F9>", desc = "Debug: Toggle breakpoint" },
      { "<F10>", desc = "Debug: Step over" },
      { "<F11>", desc = "Debug: Step into" },
      { "<S-F11>", desc = "Debug: Step out" },
    },
    config = function()
      require("debugging")
    end,
  },

  -- ── Comment.nvim: Ctrl+/ toggling ──
  {
    "numToStr/Comment.nvim",
    event = "BufReadPost",
    opts = {},
  },

  -- ── Autopairs: auto-close brackets, quotes ──
  {
    "windwp/nvim-autopairs",
    event = "InsertEnter",
    opts = { check_ts = true },
  },

  -- ── Indent guides ──
  {
    "lukas-reineke/indent-blankline.nvim",
    main = "ibl",
    event = "BufReadPost",
    opts = {
      indent = { char = "│" },
      scope = { enabled = true },
    },
  },

  -- ── Colorscheme ──
  {
    "catppuccin/nvim",
    name = "catppuccin",
    lazy = false,
    priority = 1000,
    config = function()
      require("catppuccin").setup({
        flavour = "mocha",
        transparent_background = false,
        integrations = {
          treesitter = true,
          indent_blankline = { enabled = true },
          neotree = true,
          dap = true,
          dap_ui = true,
          native_lsp = { enabled = true },
          which_key = true,
        },
      })
      vim.cmd.colorscheme("catppuccin")
    end,
  },

  -- ── Mini.surround ──
  {
    "echasnovski/mini.surround",
    event = "BufReadPost",
    opts = {},
  },

  -- ── Gitsigns ──
  {
    "lewis6991/gitsigns.nvim",
    event = "BufReadPost",
    opts = {
      signs = {
        add = { text = "│" },
        change = { text = "│" },
        delete = { text = "│" },
        topdelete = { text = "‾" },
        changedelete = { text = "~" },
      },
    },
  },

  -- ── Which-key ──
  {
    "folke/which-key.nvim",
    event = "VeryLazy",
    opts = {},
  },

  -- ── Mini.statusline ──
  {
    "echasnovski/mini.statusline",
    lazy = false,
    config = function()
      require("mini.statusline").setup({ use_icons = true })
      vim.o.showmode = false
    end,
  },
}, {
  ui = { border = "rounded" },
  checker = { enabled = false },
  performance = {
    rtp = {
      disabled_plugins = {
        "gzip", "matchit", "matchparen",
        "tarPlugin", "tohtml", "tutor", "zipPlugin",
      },
    },
  },
})
