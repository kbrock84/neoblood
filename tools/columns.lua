-- Use +luafile after editor startup. The -l script mode skips UI initialization.
local function widths()
  local cells = vim.tbl_map(function(win) return win.width end, vim.fn.getwininfo())
  io.stdout:write(("%d columns: %s\n"):format(vim.o.columns, table.concat(cells, " / ")))
end

vim.cmd("set columns=148 lines=25")
vim.cmd("leftabove 22vsplit")
vim.cmd("wincmd l")
vim.cmd("rightbelow 49vsplit")
vim.cmd("wincmd h")
widths()
vim.cmd("set columns=80 lines=24")
widths()
