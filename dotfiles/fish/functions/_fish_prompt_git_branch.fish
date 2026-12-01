function _fish_prompt_git_branch --description 'branch name (short sha when detached); empty outside a repo'
    # Two cheap plumbing calls instead of fish_git_prompt: no status scan, so
    # the prompt stays fast in large repos. Both fail silently outside a repo.
    command git symbolic-ref --quiet --short HEAD 2>/dev/null
    or command git rev-parse --short HEAD 2>/dev/null
end
