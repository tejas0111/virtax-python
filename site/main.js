// Small enhancements only: the page works without this file.
// Copy buttons on shell blocks, current section marked in the nav, hero video play.

for (const block of document.querySelectorAll("pre.shell")) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "copy";
  button.className = "copy";
  button.addEventListener("click", async () => {
    try {
      // Shell blocks mix "$ command" lines with their output; copy only the
      // executable command lines, without the "$ " prompt. Code-only blocks
      // (Python, exports) are copied as-is.
      const raw = block.firstChild.textContent || "";
      const lines = raw.split("\n");
      const commands = lines.filter((line) => line.startsWith("$ "));
      const text = commands.length
        ? commands.map((line) => line.slice(2)).join("\n")
        : raw.trimEnd();
      await navigator.clipboard.writeText(text);
      button.textContent = "copied";
      setTimeout(() => (button.textContent = "copy"), 1200);
    } catch {
      button.textContent = "select and copy";
    }
  });
  block.append(button);
}

for (const trigger of document.querySelectorAll("[data-play]")) {
  trigger.addEventListener("click", (event) => {
    const target = document.querySelector(trigger.getAttribute("data-play"));
    if (target && typeof target.play === "function") {
      // Let the anchor scroll first; play after the jump.
      window.setTimeout(() => {
        target.play().catch(() => {});
      }, 250);
    }
  });
}

const links = [...document.querySelectorAll(".top nav a")].filter((a) =>
  (a.getAttribute("href") || "").startsWith("#"),
);
const sections = links
  .map((a) => document.querySelector(a.getAttribute("href")))
  .filter(Boolean);
if (sections.length && "IntersectionObserver" in window) {
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        for (const link of links) {
          if (link.getAttribute("href") === `#${entry.target.id}`) {
            link.setAttribute("aria-current", "location");
          } else {
            link.removeAttribute("aria-current");
          }
        }
      }
    },
    { rootMargin: "-35% 0px -60% 0px" },
  );
  for (const section of sections) observer.observe(section);
}
