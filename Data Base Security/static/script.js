// Entrance stagger for table rows
document.addEventListener("DOMContentLoaded", () => {
  const rows = Array.from(document.querySelectorAll(".row-stagger"));
  rows.forEach((row, i) => {
    setTimeout(() => {
      row.style.transition = "opacity .45s ease, transform .45s ease";
      row.style.opacity = 1;
      row.style.transform = "translateY(0)";
    }, 60 * i);
  });

  // Ripple effect for buttons with .ripple
  document.body.addEventListener("click", (e) => {
    const btn = e.target.closest(".ripple");
    if (!btn) return;
    const rect = btn.getBoundingClientRect();
    const circle = document.createElement("span");
    const diameter = Math.max(rect.width, rect.height);
    const radius = diameter / 2;
    circle.style.width = circle.style.height = `${diameter}px`;
    circle.style.left = `${e.clientX - rect.left - radius}px`;
    circle.style.top = `${e.clientY - rect.top - radius}px`;
    circle.classList.add("ripple-circle");
    btn.appendChild(circle);
    setTimeout(() => circle.remove(), 600);
  });
});

// Confirm delete
function confirmDelete(name) {
  return confirm(`Remove ${name}? This revokes access and deletes their data.`);
}

// Minimal styles injected for ripple
const style = document.createElement("style");
style.textContent = `
.ripple { position: relative; overflow: hidden; }
.ripple-circle {
  position: absolute; border-radius: 50%; transform: scale(0);
  animation: ripple .6s linear; background: rgba(255,255,255,.35);
  pointer-events: none;
}
@keyframes ripple { to { transform: scale(4); opacity: 0; } }
.zoom-in { animation: zoomIn .35s ease both; }
@keyframes zoomIn { from { transform: scale(.98); opacity: .8; } to { transform: scale(1); opacity: 1; } }
`;
document.head.appendChild(style);

