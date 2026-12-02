-- SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
-- SPDX-License-Identifier: MIT

local path = require 'pandoc.path'
local includes = dofile(path.join {
  path.directory(PANDOC_SCRIPT_FILE), '..', 'vendor', 'include-files', 'include-files.lua',
})

local function expand(doc)
  local function take(name, default)
    local value = doc.meta[name]
    doc.meta[name] = nil
    return value == nil and default or pandoc.utils.stringify(value)
  end
  local input_files = PANDOC_STATE.input_files
  local root_file = #input_files == 1 and input_files[1] ~= '-' and input_files[1] or nil
  local report = take('pwt-include-report', 'false') == 'true'
  local options = {
    root_file = root_file,
    content_root = take('pwt-content-root', pandoc.system.get_working_directory()),
    markdown_format = take('pwt-include-format', 'markdown-example_lists'),
    mark_headers = take('pwt-include-mark-headers', 'false') == 'true',
    reader_options = PANDOC_READER_OPTIONS,
  }
  doc.meta['pwt-include-files'] = nil
  local expanded, dependencies = includes.expand_document(doc, options)
  if report then
    expanded.meta['pwt-include-files'] = pandoc.MetaList(pandoc.List(dependencies):map(pandoc.MetaString))
  end
  return expanded
end

return {{Pandoc = expand}}
