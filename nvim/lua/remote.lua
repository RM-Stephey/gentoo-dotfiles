-- Remote editing helpers powered by Neovim's built-in netrw.
-- Examples:
--   :RemoteEdit nestingdoll-tailscale /boot/config/go
--   :RemoteBrowse stepheybot /srv

local function split_host_path(args)
  local host, path = args:match("^(%S+)%s+(.+)$")
  if not host then
    host = vim.trim(args)
    path = "~"
  end

  if host == "" then
    vim.notify("Usage: RemoteEdit <host> [path]", vim.log.levels.WARN)
    return nil
  end

  return host, path
end

local function remote_uri(host, path)
  if path == "" or path == "~" then
    return ("scp://%s/"):format(host)
  end

  if path:sub(1, 1) == "/" then
    return ("scp://%s/%s"):format(host, path)
  end

  return ("scp://%s/%s"):format(host, path)
end

local function complete_hosts()
  local hosts = {}
  local config = vim.fn.expand("~/.ssh/config")
  if vim.fn.filereadable(config) == 1 then
    for _, line in ipairs(vim.fn.readfile(config)) do
      local names = line:match("^%s*[Hh]ost%s+(.+)$")
      if names then
        for name in names:gmatch("%S+") do
          if not name:find("[*?]") then
            table.insert(hosts, name)
          end
        end
      end
    end
  end
  return hosts
end

vim.api.nvim_create_user_command("RemoteEdit", function(opts)
  local host, path = split_host_path(opts.args)
  if not host then return end
  vim.cmd.edit(vim.fn.fnameescape(remote_uri(host, path)))
end, {
  nargs = "+",
  complete = complete_hosts,
  desc = "Edit a remote file over SSH via scp://",
})

vim.api.nvim_create_user_command("RemoteBrowse", function(opts)
  local host, path = split_host_path(opts.args)
  if not host then return end
  vim.cmd.Explore(vim.fn.fnameescape(remote_uri(host, path)))
end, {
  nargs = "+",
  complete = complete_hosts,
  desc = "Browse remote files over SSH via scp://",
})
