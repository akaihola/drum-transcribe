// The desktop practice player persists from fetching through finished audio.
import { Practice } from "./practice.js?v=20261108-ready-part";

function decorate() {
  for (const section of document.querySelectorAll("section[data-song]")) {
    const version = section.version;
    if (!version) continue;
    if (!section.practice) {
      const css = Object.assign(document.createElement("link"), {
        rel: "stylesheet", href: "/static/mobile.css?v=20261108-ready-part"
      });
      document.head.append(css);
      new Practice(section, section.firstElementChild);
      Object.assign(section.practice.el.style, { maxWidth: "40rem", margin: "1rem auto" });
    }
    section.practice.update(version);
  }
}
document.addEventListener("rendered", decorate);
decorate();
