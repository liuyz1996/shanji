"""Small hooks into the archived desktop event handlers for this UI only."""


def install(once, block):
    """Install after the excerpt-aware feed and receipt adapters."""
    once("if(e.target.closest('.take-source')){",
         "if(e.target.closest('.take-source,.retake-source')){")
    once("    if(saved&&plus){actOn('view-saved',saved.id,plus);return}",
         "    if(saved&&!e.target.closest('.retake-source')){openSheet('detail',saved.id);return}")
    once("  selectedSources.clear();choosing=false;\n  closeSheet();\n  if(wasSearch)",
         "  releaseCommitted(values);\n  closeSheet();\n  if(wasSearch)")
