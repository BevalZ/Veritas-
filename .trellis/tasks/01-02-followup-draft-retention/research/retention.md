# Observations on 582ca15

- The baseline passes 331 tests. Its same-run tests read the shared loader, simulate a blocked history directory and exercise eight threads. The desktop window only offers generation and the HTML button closes over the last fetched response.
- With a temporary directory, a hand-edited letter and five independent writers released at a barrier, the live file contained one new text. All five archives contained the same manual edit. The log retained two of six entries. The action service and native GUI can run in separate processes.
- Injecting PermissionError at Path.replace for either JSON file still produced a successful /generate result and changed the live draft. The shared cache helpers swallow errors. A truncated log was silently replaced with one entry.
- Keep the stable Markdown names and previous_draft_path, use an OS lock for cooperating writers, and validate the existing log before modifying files. Stage the related files next to their targets with recovery copies for metadata. A shared cache policy change would affect unrelated operations. A database migration would break existing direct Markdown editors.
- Both clients already call the same writer and have a common report context. Refresh their previews via the shared loader. Existing request handlers and the desktop worker can propagate save exceptions.

## Forced process exit on d2a6649

A subprocess called os._exit after each successful file replacement for a hand-edited comment. Reopening after the first replacement returned the old body with the new title. After the second it also reported two generations although the second body had never been published. After the final Markdown replacement the body, title and both records agreed. Ordinary exception handling never ran in these cases. A subsequent load or save needs to resolve an interrupted write while holding the directory lock.
