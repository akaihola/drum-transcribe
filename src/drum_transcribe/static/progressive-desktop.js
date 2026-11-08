// During extraction, desktop users get the same early practice player.
import { Practice } from "./practice.js?v=20261108-stream";

function decorate() {
  for (const section of document.querySelectorAll("section[data-song]")) {
    const version = section.version;
    if (!version || (!section.practice && (!version.stream || version.drumless))) continue;
    if (!section.practice) {
      const css = Object.assign(document.createElement("link"), {
        rel: "stylesheet", href: "/static/mobile.css?v=20261108-stream"
      });
      document.head.append(css);
      new Practice(section, section.recording?.ui || section.querySelector(".flow"));
      Object.assign(section.practice.el.style, { maxWidth: "40rem", margin: "1rem auto" });
    }
    section.practice.update(version);
  }
}
document.addEventListener("rendered", decorate);
decorate();
