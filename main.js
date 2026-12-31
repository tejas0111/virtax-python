// Small enhancements only: the page works without this file.
// Copy buttons on shell blocks, current section marked in the nav, hero video play.

document.documentElement.classList.add("js");
const menuButton = document.querySelector(".nav-toggle");
const siteNav = document.querySelector(".site-nav");
if (menuButton && siteNav) {
  const closeMenu = () => {
    menuButton.setAttribute("aria-expanded", "false");
    siteNav.classList.remove("is-open");
  };
  menuButton.addEventListener("click", () => {
    const expanded = menuButton.getAttribute("aria-expanded") !== "true";
    menuButton.setAttribute("aria-expanded", String(expanded));
    siteNav.classList.toggle("is-open", expanded);
  });
  siteNav.addEventListener("click", (event) => {
    if (event.target.closest("a")) closeMenu();
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menuButton.getAttribute("aria-expanded") === "true") {
      closeMenu();
      menuButton.focus();
    }
  });
  window.matchMedia("(max-width: 640px)").addEventListener("change", closeMenu);
}

// Open any evidence disclosure targeted by an incoming or in-page fragment.
function revealFragment() {
  let id;
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { return; }
  const target = document.getElementById(id);
  if (!target) return;
  let revealed = false;
  for (let parent = target; parent; parent = parent.parentElement) {
    if (parent.tagName === "DETAILS" && !parent.open) {
      parent.open = true;
      revealed = true;
    }
  }
  if (revealed) requestAnimationFrame(() => target.scrollIntoView({block: "start"}));
}
revealFragment();
window.addEventListener("hashchange", revealFragment);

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
