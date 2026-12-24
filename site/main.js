// Small enhancements only: the page works without this file.
// Copy buttons on shell blocks, and the current section marked in the nav.

for (const block of document.querySelectorAll("pre.shell")) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "copy";
  button.className = "copy";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(block.firstChild.textContent);
      button.textContent = "copied";
      setTimeout(() => (button.textContent = "copy"), 1200);
    } catch {
      button.textContent = "select and copy";
    }
  });
  block.append(button);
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
    { rootMargin: "-40% 0px -55% 0px" },
  );
  for (const section of sections) observer.observe(section);
}
