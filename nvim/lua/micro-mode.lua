-- Micro-mode: Makes neovim behave like micro/nano — always in insert mode.
-- Normal mode is only entered transiently for operations, then returns to insert.
-- Excludes special buffers: file tree, debug panels, terminals, help, etc.

local augroup = vim.api.nvim_create_augroup("MicroMode", { clear = true })

local function is_editable_buffer()
  local bt = vim.bo.buftype
  local ft = vim.bo.filetype

  -- Skip non-file buffers
  if bt ~= "" then return false end
  if not vim.bo.modifiable then return false end

  -- Skip plugin UIs
  local skip_filetypes = {
    "neo-tree", "NvimTree", "netrw", "lazy", "mason",
    "dapui_scopes", "dapui_breakpoints", "dapui_stacks", "dapui_watches",
    "dapui_console", "dap-repl", "dap-float",
    "qf", "help", "man", "notify", "noice",
  }
  for _, skip in ipairs(skip_filetypes) do
    if ft == skip then return false end
  end

  return true
end

-- Start in insert mode when entering an editable buffer
vim.api.nvim_create_autocmd("BufEnter", {
  group = augroup,
  callback = function()
    if is_editable_buffer() then
      vim.schedule(function()
        if is_editable_buffer() and vim.api.nvim_get_mode().mode == "n" then
          vim.cmd("startinsert")
        end
      end)
    end
  end,
})

-- Start insert on VimEnter
vim.api.nvim_create_autocmd("VimEnter", {
  group = augroup,
  callback = function()
    if is_editable_buffer() then
      vim.schedule(function()
        vim.cmd("startinsert")
      end)
    end
  end,
})

-- After closing command-line, return to insert for editable buffers
vim.api.nvim_create_autocmd("CmdlineLeave", {
  group = augroup,
  callback = function()
    vim.schedule(function()
      if is_editable_buffer() and vim.api.nvim_get_mode().mode == "n" then
        vim.cmd("startinsert")
      end
    end)
  end,
})
