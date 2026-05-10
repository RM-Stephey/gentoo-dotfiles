-- Micro-like keybindings
-- Goal: Ctrl+S save, Ctrl+Q quit, Ctrl+Z undo, Ctrl+Y redo, etc.
-- Works across all modes so it feels like a normal editor.

local map = vim.keymap.set

-- Ctrl+S  → Save (uses smart sudo-save, loaded separately)
-- Defined in sudo-save.lua

-- Ctrl+Q  → Quit
map({ "n", "i", "v" }, "<C-q>", function()
  if vim.bo.modified then
    local choice = vim.fn.confirm("Unsaved changes. Quit anyway?", "&Yes\n&No\n&Save and quit", 2)
    if choice == 1 then
      vim.cmd("qa!")
    elseif choice == 3 then
      vim.cmd("wa")
      vim.cmd("qa")
    end
  else
    vim.cmd("qa")
  end
end, { desc = "Quit (with unsaved prompt)" })

-- Ctrl+Z  → Undo
map("n", "<C-z>", "u", { desc = "Undo" })
map("i", "<C-z>", "<C-o>u", { desc = "Undo" })

-- Ctrl+Y  → Redo
map("n", "<C-y>", "<C-r>", { desc = "Redo" })
map("i", "<C-y>", "<C-o><C-r>", { desc = "Redo" })

-- Ctrl+A  → Select all
map({ "n", "i" }, "<C-a>", "<Esc>ggVG", { desc = "Select all" })

-- Ctrl+C  → Copy (visual mode)
map("v", "<C-c>", '"+y', { desc = "Copy" })

-- Ctrl+X  → Cut (visual mode)
map("v", "<C-x>", '"+d', { desc = "Cut" })

-- Ctrl+V  → Paste (all modes)
map("n", "<C-v>", '"+p', { desc = "Paste" })
map("i", "<C-v>", '<C-o>"+p', { desc = "Paste" })
map("v", "<C-v>", '"+p', { desc = "Paste" })

-- Ctrl+D  → Duplicate line
map("n", "<C-d>", "yyp", { desc = "Duplicate line" })
map("i", "<C-d>", "<Esc>yypi", { desc = "Duplicate line" })

-- Ctrl+K  → Delete line (like micro)
map("n", "<C-k>", "dd", { desc = "Delete line" })
map("i", "<C-k>", "<Esc>ddi", { desc = "Delete line" })

-- Ctrl+/  → Toggle comment (requires Comment.nvim plugin)
map("n", "<C-_>", function()
  require("Comment.api").toggle.linewise.current()
end, { desc = "Toggle comment" })
map("i", "<C-_>", function()
  vim.cmd("stopinsert")
  require("Comment.api").toggle.linewise.current()
  vim.cmd("startinsert")
end, { desc = "Toggle comment" })
map("v", "<C-_>", function()
  local esc = vim.api.nvim_replace_termcodes("<Esc>", true, false, true)
  vim.api.nvim_feedkeys(esc, "nx", false)
  require("Comment.api").toggle.linewise(vim.fn.visualmode())
end, { desc = "Toggle comment" })

-- Ctrl+F  → Find (search)
map({ "n", "i" }, "<C-f>", function()
  vim.cmd("stopinsert")
  vim.api.nvim_feedkeys("/", "n", false)
end, { desc = "Find" })

-- Ctrl+R  → Find and replace (Ctrl+H reserved for backspace in terminals)
map({ "n", "i" }, "<C-r>", function()
  vim.cmd("stopinsert")
  vim.api.nvim_feedkeys(":%s/", "n", false)
end, { desc = "Find and replace" })

-- Ctrl+G  → Go to line
map({ "n", "i" }, "<C-g>", function()
  vim.cmd("stopinsert")
  vim.ui.input({ prompt = "Go to line: " }, function(input)
    if input and tonumber(input) then
      vim.cmd(input)
      vim.cmd("startinsert")
    end
  end)
end, { desc = "Go to line" })

-- Escape  → Return to insert mode (micro-like: always editing)
map("n", "<Escape>", function()
  vim.cmd("nohlsearch")
  vim.cmd("startinsert")
end, { desc = "Clear search + return to insert" })

-- Tab / Shift+Tab → Indent/dedent in visual mode
map("v", "<Tab>", ">gv", { desc = "Indent" })
map("v", "<S-Tab>", "<gv", { desc = "Dedent" })

-- Shift+Tab → Dedent in insert mode
map("i", "<S-Tab>", "<C-d>", { desc = "Dedent" })

-- Home key → smart home (first non-blank, then col 0)
map({ "n", "i", "v" }, "<Home>", function()
  local col = vim.fn.col(".")
  vim.cmd("normal! ^")
  if vim.fn.col(".") == col then
    vim.cmd("normal! 0")
  end
end, { desc = "Smart home" })

-- Ctrl+Left/Right → word movement
map("i", "<C-Left>", "<C-o>b", { desc = "Word left" })
map("i", "<C-Right>", "<C-o>w", { desc = "Word right" })

-- Ctrl+Backspace → delete word backward
map("i", "<C-BS>", "<C-w>", { desc = "Delete word backward" })
map("i", "<C-H>", "<C-w>", { desc = "Delete word backward (terminal)" })

-- Shift+Arrow → visual selection from insert mode (like normal editors)
map("i", "<S-Left>", "<Esc>v<Left>", { desc = "Select left" })
map("i", "<S-Right>", "<Esc>v<Right>", { desc = "Select right" })
map("i", "<S-Up>", "<Esc>v<Up>", { desc = "Select up" })
map("i", "<S-Down>", "<Esc>v<Down>", { desc = "Select down" })

-- From visual mode, Shift+Arrow extends selection
map("v", "<S-Left>", "<Left>", { desc = "Extend left" })
map("v", "<S-Right>", "<Right>", { desc = "Extend right" })
map("v", "<S-Up>", "<Up>", { desc = "Extend up" })
map("v", "<S-Down>", "<Down>", { desc = "Extend down" })

-- ── Buffer/Tab navigation (like browser tabs) ──
map({ "n", "i" }, "<C-Tab>", function()
  vim.cmd("stopinsert")
  vim.cmd("bnext")
end, { desc = "Next tab" })
map({ "n", "i" }, "<C-S-Tab>", function()
  vim.cmd("stopinsert")
  vim.cmd("bprevious")
end, { desc = "Previous tab" })

-- Alt+1-9 → jump to buffer by position
for i = 1, 9 do
  map({ "n", "i" }, "<A-" .. i .. ">", function()
    vim.cmd("stopinsert")
    vim.cmd("BufferLineGoToBuffer " .. i)
  end, { desc = "Go to tab " .. i })
end

-- Ctrl+W → close current buffer (keep window open)
map({ "n", "i" }, "<C-w>", function()
  vim.cmd("stopinsert")
  local bufs = vim.fn.getbufinfo({ buflisted = 1 })
  if #bufs <= 1 then
    vim.cmd("enew")
  else
    vim.cmd("bprevious")
  end
  vim.cmd("bdelete #")
end, { desc = "Close tab" })

-- ── F8 → Run current file ──
map({ "n", "i" }, "<F8>", function()
  vim.cmd("stopinsert")
  vim.cmd("write")
  local ft = vim.bo.filetype
  local file = vim.fn.expand("%:p")
  local dir = vim.fn.expand("%:p:h")
  local cmd

  if ft == "go" then
    cmd = "go run " .. vim.fn.shellescape(file)
  elseif ft == "python" then
    cmd = "python3 " .. vim.fn.shellescape(file)
  elseif ft == "rust" then
    cmd = "cd " .. vim.fn.shellescape(dir) .. " && cargo run"
  elseif ft == "javascript" or ft == "typescript" then
    cmd = "node " .. vim.fn.shellescape(file)
  elseif ft == "lua" then
    cmd = "lua " .. vim.fn.shellescape(file)
  elseif ft == "sh" or ft == "bash" or ft == "fish" then
    cmd = "bash " .. vim.fn.shellescape(file)
  elseif ft == "c" then
    local out = vim.fn.shellescape(dir .. "/a.out")
    cmd = "gcc -o " .. out .. " " .. vim.fn.shellescape(file) .. " && " .. out
  elseif ft == "cpp" then
    local out = vim.fn.shellescape(dir .. "/a.out")
    cmd = "g++ -o " .. out .. " " .. vim.fn.shellescape(file) .. " && " .. out
  else
    vim.notify("No run command for filetype: " .. ft, vim.log.levels.WARN)
    return
  end

  -- Open a terminal split at the bottom and run the command
  vim.cmd("botright 15split | terminal " .. cmd)
  vim.cmd("startinsert")
end, { desc = "Run current file" })

-- Close terminal with Escape
vim.api.nvim_create_autocmd("TermOpen", {
  callback = function()
    local buf = vim.api.nvim_get_current_buf()
    vim.keymap.set("t", "<Escape>", function()
      vim.cmd("stopinsert")
      -- If the process exited, close the window
      local job_id = vim.b[buf].terminal_job_id
      if job_id and vim.fn.jobwait({ job_id }, 0)[1] ~= -1 then
        vim.cmd("bdelete!")
      end
    end, { buffer = buf, desc = "Exit terminal / close if done" })
  end,
})
