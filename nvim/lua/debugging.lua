-- Debug Adapter Protocol (DAP) configuration
-- F5 = start/continue, F9 = breakpoint, F10 = step over, F11 = step into

local dap = require("dap")
local dapui = require("dapui")

-- ── DAP UI setup ──
dapui.setup({
  layouts = {
    {
      elements = {
        { id = "scopes", size = 0.35 },
        { id = "breakpoints", size = 0.15 },
        { id = "stacks", size = 0.25 },
        { id = "watches", size = 0.25 },
      },
      position = "left",
      size = 40,
    },
    {
      elements = {
        { id = "repl", size = 0.5 },
        { id = "console", size = 0.5 },
      },
      position = "bottom",
      size = 12,
    },
  },
  floating = { border = "rounded" },
})

-- Virtual text (show variable values inline)
require("nvim-dap-virtual-text").setup({})

-- Go debugging via delve
require("dap-go").setup({
  dap_configurations = {
    {
      type = "go",
      name = "Debug current file",
      request = "launch",
      program = "${file}",
    },
    {
      type = "go",
      name = "Debug package",
      request = "launch",
      program = "./${relativeFileDirname}",
    },
    {
      type = "go",
      name = "Debug test",
      request = "launch",
      mode = "test",
      program = "./${relativeFileDirname}",
    },
  },
})

-- Auto open/close DAP UI with debug sessions
dap.listeners.before.attach.dapui_config = function() dapui.open() end
dap.listeners.before.launch.dapui_config = function() dapui.open() end
dap.listeners.before.event_terminated.dapui_config = function() dapui.close() end
dap.listeners.before.event_exited.dapui_config = function() dapui.close() end

-- ── Keybindings (work from insert mode too) ──
local map = vim.keymap.set

map({ "n", "i" }, "<F5>", function()
  vim.cmd("stopinsert")
  dap.continue()
end, { desc = "Debug: Start/Continue" })

map({ "n", "i" }, "<S-F5>", function()
  vim.cmd("stopinsert")
  dap.terminate()
  dapui.close()
end, { desc = "Debug: Stop" })

map({ "n", "i" }, "<F9>", function()
  dap.toggle_breakpoint()
end, { desc = "Debug: Toggle breakpoint" })

map({ "n", "i" }, "<S-F9>", function()
  vim.cmd("stopinsert")
  vim.ui.input({ prompt = "Breakpoint condition: " }, function(cond)
    if cond and cond ~= "" then
      dap.set_breakpoint(cond)
    end
  end)
end, { desc = "Debug: Conditional breakpoint" })

map({ "n", "i" }, "<F10>", function()
  vim.cmd("stopinsert")
  dap.step_over()
end, { desc = "Debug: Step over" })

map({ "n", "i" }, "<F11>", function()
  vim.cmd("stopinsert")
  dap.step_into()
end, { desc = "Debug: Step into" })

map({ "n", "i" }, "<S-F11>", function()
  vim.cmd("stopinsert")
  dap.step_out()
end, { desc = "Debug: Step out" })

-- Breakpoint signs
vim.fn.sign_define("DapBreakpoint", { text = "●", texthl = "DiagnosticError", linehl = "", numhl = "" })
vim.fn.sign_define("DapBreakpointCondition", { text = "◆", texthl = "DiagnosticWarn", linehl = "", numhl = "" })
vim.fn.sign_define("DapStopped", { text = "▶", texthl = "DiagnosticInfo", linehl = "DapStoppedLine", numhl = "" })

-- Highlight for the stopped line
vim.api.nvim_set_hl(0, "DapStoppedLine", { bg = "#2e3440" })
