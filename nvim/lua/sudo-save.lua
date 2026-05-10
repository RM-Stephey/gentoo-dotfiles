-- Smart sudo-save: only escalate to sudo when the file actually needs it.
-- Does NOT default to sudo, preserving normal ownership on writable files.

local map = vim.keymap.set

local function is_remote_buffer()
  local name = vim.api.nvim_buf_get_name(0)
  return name:match("^%w[%w+.-]*://") ~= nil
end

local function file_needs_sudo()
  if is_remote_buffer() then
    return false
  end

  local filepath = vim.fn.expand("%:p")
  if filepath == "" then
    return false
  end

  if vim.fn.filewritable(filepath) == 1 then
    return false
  end

  -- New file: check if parent directory is writable
  if vim.fn.filereadable(filepath) == 0 then
    local parent = vim.fn.fnamemodify(filepath, ":h")
    if vim.fn.isdirectory(parent) == 1 and vim.fn.filewritable(parent) == 2 then
      return false
    end
  end

  return true
end

local function sudo_write()
  if is_remote_buffer() then
    vim.notify("Remote buffers should be saved with normal :write", vim.log.levels.WARN)
    return false
  end

  local filepath = vim.fn.expand("%:p")
  if filepath == "" then
    vim.notify("No file name — use :w filename", vim.log.levels.WARN)
    return false
  end

  -- Write buffer to a temp file, then sudo mv it into place
  local tmpfile = vim.fn.tempname()
  vim.cmd("silent write! " .. vim.fn.fnameescape(tmpfile))

  -- Use sudo tee to write (preserves original ownership/permissions)
  local cmd = string.format("sudo tee %s < %s > /dev/null", vim.fn.shellescape(filepath), vim.fn.shellescape(tmpfile))
  local result = vim.fn.system(cmd)
  local ok = vim.v.shell_error == 0

  vim.fn.delete(tmpfile)

  if ok then
    vim.cmd("silent edit!")
    vim.notify("Saved with sudo: " .. filepath, vim.log.levels.INFO)
  else
    vim.notify("Sudo save failed: " .. result, vim.log.levels.ERROR)
  end

  vim.schedule(function()
    if vim.bo.buftype == "" and vim.bo.modifiable then
      vim.cmd("startinsert")
    end
  end)

  return ok
end

local function smart_save()
  if is_remote_buffer() then
    local ok, err = pcall(vim.cmd, "silent write")
    if not ok then
      vim.notify("Remote save failed: " .. tostring(err), vim.log.levels.ERROR)
    end
    return
  end

  local filepath = vim.fn.expand("%:p")

  -- No filename yet — prompt for one
  if filepath == "" then
    vim.cmd("stopinsert")
    vim.ui.input({ prompt = "Save as: ", default = vim.fn.getcwd() .. "/" }, function(name)
      if name and name ~= "" then
        vim.cmd("write " .. vim.fn.fnameescape(name))
        vim.cmd("startinsert")
      end
    end)
    return
  end

  if file_needs_sudo() then
    local choice = vim.fn.confirm(
      "File requires elevated permissions. Save with sudo?",
      "&Yes\n&No", 1
    )
    if choice == 1 then
      sudo_write()
    end
  else
    local ok, err = pcall(vim.cmd, "silent write")
    if not ok then
      local choice = vim.fn.confirm(
        "Save failed. Try with sudo?",
        "&Yes\n&No", 1
      )
      if choice == 1 then
        sudo_write()
      end
    end
  end
end

-- Ctrl+S → smart save (all modes)
map({ "n", "i", "v" }, "<C-s>", function()
  vim.cmd("stopinsert")
  smart_save()
  vim.schedule(function()
    if vim.bo.buftype == "" and vim.bo.modifiable then
      vim.cmd("startinsert")
    end
  end)
end, { desc = "Smart save (sudo if needed)" })

-- Also override :w and :W for convenience
vim.api.nvim_create_user_command("W", function()
  smart_save()
end, { desc = "Smart save (sudo if needed)" })

vim.api.nvim_create_user_command("SudoWrite", function()
  sudo_write()
end, { desc = "Force sudo save" })
