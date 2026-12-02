--- include-files.lua – filter to include Markdown files
---
--- Copyright: © 2019–2021 Albert Krewinkel
--- License:   MIT – see LICENSE file for details
-- SPDX-FileCopyrightText: 2019-2021 Albert Krewinkel
-- SPDX-FileCopyrightText: 2026 Arm Limited and/or its affiliates <open-source-office@arm.com>
-- SPDX-License-Identifier: MIT
-- Locally maintained; see UPSTREAM.md for the original revision and changes.

PANDOC_VERSION:must_be_at_least '2.17'

local path = require 'pandoc.path'
local system = require 'pandoc.system'

local function absolute(filename, directory)
  local full = path.normalize(path.is_relative(filename)
    and path.join({directory, filename}) or filename)
  -- pandoc.path.normalize deliberately retains '..'. Collapse it lexically
  -- for stack comparisons; this does not claim to resolve symlink aliases.
  local parts = {}
  for _, component in ipairs(path.split(full)) do
    if component == '..' then
      if #parts > 1 then parts[#parts] = nil end
    elseif component ~= '.' then
      parts[#parts + 1] = component
    end
  end
  return path.join(parts)
end

local function enabled(value)
  if value == nil or value == false then return false end
  return pandoc.utils.stringify(value) ~= 'false'
end

local function expand_document(doc, options)
  local content_root = absolute(options.content_root, system.get_working_directory())
  local root_file = options.root_file and absolute(options.root_file, system.get_working_directory())
  local stack, active, dependencies, seen = {}, {}, {}, {}
  local include_auto = enabled(doc.meta['include-auto'])

  local function fail(message)
    local names = {}
    for _, filename in ipairs(stack) do
      names[#names + 1] = path.make_relative(filename, content_root)
    end
    error('include-files: ' .. message .. '\ninclude chain: '
      .. table.concat(names, ' -> '), 0)
  end

  local function remember(filename)
    if not seen[filename] then
      seen[filename] = true
      dependencies[#dependencies + 1] = filename
    end
  end

  -- Rebase only this file's nodes, before inserting any child content.
  local function rebase(target, directory, is_image)
    if target:match('^[%a][%w+.-]*:') or target:sub(1, 2) == '//'
        or target:sub(1, 1) == '#' or target == '' then
      return target
    end
    local filename, suffix = target:match('^([^?#]*)(.*)$')
    if filename == '' then return target end
    local resolved
    if filename:match('^build/img/') or filename:match('^src/img/') then
      resolved = absolute(filename, content_root)
    else
      resolved = absolute(filename, directory)
    end
    local relative = path.make_relative(resolved, content_root)
    if is_image and relative:match('^src/img/') then
      relative = 'build/img/' .. relative:sub(9)
    end
    return relative .. suffix
  end

  local function update_contents(blocks, directory)
    return pandoc.Div(blocks):walk {
      Link = function(link)
        link.target = rebase(link.target, directory, false)
        return link
      end,
      Image = function(image)
        image.src = rebase(image.src, directory, true)
        return image
      end,
      CodeBlock = function(cb)
        if cb.attributes.include then
          cb.attributes.include = rebase(cb.attributes.include, directory, false)
        end
        return cb
      end,
      Header = function(header)
        if options.mark_headers then header.attributes['pwt-include-origin'] = 'true' end
        return header
      end,
    }.content
  end

  local expand_blocks
  local function read_include(filename, format, shift)
    stack[#stack + 1] = filename
    local was_active = active[filename]
    local ok, result = pcall(function()
      if active[filename] then fail('recursive include') end
      if #stack > 65 then fail('maximum include depth (64) exceeded') end
      active[filename] = true
      local fh, open_error = io.open(filename, 'r')
      if not fh then fail('cannot read "' .. filename .. '": ' .. open_error) end
      local text, read_error = fh:read '*a'
      fh:close()
      if not text then fail('cannot read "' .. filename .. '": ' .. read_error) end
      remember(filename)
      local parsed, contents = pcall(pandoc.read, text, format, options.reader_options)
      if not parsed then fail('cannot parse "' .. filename .. '": ' .. tostring(contents)) end
      local directory = path.directory(filename)
      local blocks = expand_blocks(update_contents(contents.blocks, directory), directory)
      return pandoc.Div(blocks):walk {
        Header = function(header)
          local level = header.level + shift
          if level < 1 or level > 6 then
            fail('heading "' .. pandoc.utils.stringify(header.content)
              .. '" would have invalid level ' .. level)
          end
          header.level = level
          return header
        end,
      }.content
    end)
    -- The failing recursive call must not clear its ancestor's active entry.
    active[filename] = was_active
    stack[#stack] = nil
    if not ok then error(result, 0) end
    return result
  end

  expand_blocks = function(blocks, directory)
    -- Each containing file has its own heading context. A child's headings
    -- do not change the context of subsequent directives in its parent.
    local last_heading_level = 0
    return pandoc.Div(blocks):walk {
      traverse = 'topdown',
      Header = function(header) last_heading_level = header.level end,
      CodeBlock = function(cb)
        if not cb.classes:includes 'include' then return end
        if not root_file then
          fail('includes require exactly one named input file; stdin and multiple inputs are unsupported')
        end
        local shift_input = cb.attributes['shift-heading-level-by']
        local shift = include_auto and last_heading_level or 0
        if shift_input then
          shift = tonumber(shift_input)
          if not shift or not shift_input:match('^[+-]?%d+$') then
            fail('invalid shift-heading-level-by "' .. shift_input .. '"; expected an integer')
          end
        end
        local result = pandoc.List()
        for line in cb.text:gmatch('[^\n]+') do
          line = line:match('^%s*(.-)%s*$')
          if line ~= '' and line:sub(1, 2) ~= '//' then
            if line:match('^[%a][%w+.-]*:') then fail('include filenames must be local: ' .. line) end
            result:extend(read_include(absolute(line, directory),
              cb.attributes.format or options.markdown_format, shift))
          end
        end
        return result, false -- Children have already been expanded recursively.
      end,
    }.content
  end

  if root_file then
    stack[1], active[root_file] = root_file, true
    remember(root_file)
  end
  doc.blocks = expand_blocks(doc.blocks, root_file and path.directory(root_file) or content_root)
  return doc, dependencies
end

return {expand_document = expand_document}
