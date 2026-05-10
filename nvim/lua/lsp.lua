-- LSP configuration for Neovim 0.11+ (native vim.lsp.config API)
-- F4 = show docs for keyword under cursor

local cmp = require("cmp")
local luasnip = require("luasnip")

-- Load friendly-snippets collection
require("luasnip.loaders.from_vscode").lazy_load()

-- ── Autocompletion ──
cmp.setup({
  snippet = {
    expand = function(args)
      luasnip.lsp_expand(args.body)
    end,
  },
  mapping = cmp.mapping.preset.insert({
    ["<C-Space>"] = cmp.mapping.complete(),
    ["<CR>"] = cmp.mapping.confirm({ select = true }),
    ["<C-n>"] = cmp.mapping.select_next_item(),
    ["<C-p>"] = cmp.mapping.select_prev_item(),
    ["<C-e>"] = cmp.mapping.abort(),
    ["<Tab>"] = cmp.mapping(function(fallback)
      if cmp.visible() then
        cmp.select_next_item()
      elseif luasnip.expand_or_jumpable() then
        luasnip.expand_or_jump()
      else
        fallback()
      end
    end, { "i", "s" }),
    ["<S-Tab>"] = cmp.mapping(function(fallback)
      if cmp.visible() then
        cmp.select_prev_item()
      elseif luasnip.jumpable(-1) then
        luasnip.jump(-1)
      else
        fallback()
      end
    end, { "i", "s" }),
  }),
  sources = cmp.config.sources({
    { name = "nvim_lsp" },
    { name = "luasnip" },
    { name = "path" },
  }, {
    { name = "buffer" },
  }),
  window = {
    completion = cmp.config.window.bordered(),
    documentation = cmp.config.window.bordered(),
  },
})

-- ── LSP capabilities (advertise completion support to servers) ──
local capabilities = require("cmp_nvim_lsp").default_capabilities()

-- ── Keybinds that activate when an LSP attaches ──
vim.api.nvim_create_autocmd("LspAttach", {
  group = vim.api.nvim_create_augroup("LspKeybinds", { clear = true }),
  callback = function(ev)
    local map = function(mode, key, fn, desc)
      vim.keymap.set(mode, key, fn, { buffer = ev.buf, desc = "LSP: " .. desc })
    end

    -- F4 = show documentation
    map({ "n", "i" }, "<F4>", function()
      vim.cmd("stopinsert")
      vim.lsp.buf.hover()
    end, "Show docs for keyword")

    -- F3 / F12 = go to definition
    map({ "n", "i" }, "<F3>", function()
      vim.cmd("stopinsert")
      vim.lsp.buf.definition()
    end, "Go to definition")
    map({ "n", "i" }, "<F12>", function()
      vim.cmd("stopinsert")
      vim.lsp.buf.definition()
    end, "Go to definition")

    -- Shift+F4 = signature help
    map({ "n", "i" }, "<S-F4>", function()
      vim.lsp.buf.signature_help()
    end, "Signature help")

    -- F6 = rename symbol
    map({ "n", "i" }, "<F6>", function()
      vim.cmd("stopinsert")
      vim.lsp.buf.rename()
    end, "Rename symbol")

    -- F7 = code actions
    map({ "n", "i" }, "<F7>", function()
      vim.cmd("stopinsert")
      vim.lsp.buf.code_action()
    end, "Code actions")

    -- Diagnostics navigation
    map({ "n", "i" }, "<C-j>", function()
      vim.diagnostic.goto_next()
    end, "Next diagnostic")
    map({ "n", "i" }, "<C-k>", function()
      vim.diagnostic.goto_prev()
    end, "Previous diagnostic")
  end,
})

-- ── Diagnostic display ──
vim.diagnostic.config({
  virtual_text = { spacing = 4, prefix = "●" },
  signs = true,
  underline = true,
  update_in_insert = false,
  float = { border = "rounded" },
})

-- ── Go (gopls) — native vim.lsp.config ──
vim.lsp.config("gopls", {
  cmd = { "gopls" },
  filetypes = { "go", "gomod", "gowork", "gotmpl" },
  root_markers = { "go.mod", "go.work", ".git" },
  capabilities = capabilities,
  settings = {
    gopls = {
      analyses = {
        unusedparams = true,
        shadow = true,
        nilness = true,
        unusedwrite = true,
        useany = true,
      },
      staticcheck = true,
      gofumpt = true,
      hints = {
        assignVariableTypes = true,
        compositeLiteralFields = true,
        compositeLiteralTypes = true,
        constantValues = true,
        functionTypeParameters = true,
        parameterNames = true,
        rangeVariableTypes = true,
      },
    },
  },
})
vim.lsp.enable("gopls")

-- ── Lua (for editing nvim config) ──
vim.lsp.config("lua_ls", {
  cmd = { "lua-language-server" },
  filetypes = { "lua" },
  root_markers = { ".luarc.json", ".luarc.jsonc", ".luacheckrc", ".stylua.toml", "stylua.toml", ".git" },
  capabilities = capabilities,
  settings = {
    Lua = {
      runtime = { version = "LuaJIT" },
      diagnostics = { globals = { "vim" } },
      workspace = {
        library = vim.api.nvim_get_runtime_file("", true),
        checkThirdParty = false,
      },
      telemetry = { enable = false },
    },
  },
})
vim.lsp.enable("lua_ls")

-- Auto-format Go files on save (goimports + gofumpt via gopls)
vim.api.nvim_create_autocmd("BufWritePre", {
  pattern = "*.go",
  callback = function()
    local clients = vim.lsp.get_clients({ bufnr = 0, name = "gopls" })
    if #clients == 0 then return end

    local encoding = clients[1].offset_encoding or "utf-16"
    local params = vim.lsp.util.make_range_params(0, encoding)
    params.context = { only = { "source.organizeImports" } }
    local result = vim.lsp.buf_request_sync(0, "textDocument/codeAction", params, 1000)
    for _, res in pairs(result or {}) do
      for _, r in pairs(res.result or {}) do
        if r.edit then
          vim.lsp.util.apply_workspace_edit(r.edit, encoding)
        end
      end
    end
    vim.lsp.buf.format({ async = false })
  end,
})
