document.addEventListener("DOMContentLoaded", () => {
  const presetsEl = document.getElementById("presets-data");
  const presets = presetsEl ? JSON.parse(presetsEl.textContent || "{}") : {};

  document.querySelectorAll("[data-preset]").forEach((button) => {
    button.addEventListener("click", () => {
      const data = presets[button.dataset.preset];
      if (!data) return;
      for (const [key, value] of Object.entries(data)) {
        const input = document.getElementById(key);
        if (input) {
          input.value = value;
          input.classList.remove("invalid");
        }
      }
    });
  });

  const clearBtn = document.getElementById("clear-form-btn");
  if (clearBtn) {
    clearBtn.addEventListener("click", () => {
      const form = document.getElementById("predict-form");
      if (!form) return;
      form.querySelectorAll("input").forEach((el) => {
        el.value = "";
        el.classList.remove("invalid");
      });
    });
  }
});
