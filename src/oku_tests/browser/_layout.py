"""What the page has to lay out in."""

# The width a fixed or centred box has to work with. The kit reserves the scrollbar's
# gutter, and headless Linux reserves it while hiding the scrollbar: there `innerWidth`
# and `clientWidth` still count those 15px. A fixed box spanning the viewport does not.
LAYOUT_WIDTH = """(() => {
  const probe = document.body.appendChild(document.createElement('div'));
  probe.style.cssText = 'position:fixed;inset:0;visibility:hidden';
  const width = probe.getBoundingClientRect().width;
  probe.remove();
  return width;
})()"""
