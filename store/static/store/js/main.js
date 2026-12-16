/* EShop storefront interactions (progressive enhancement only). */
(function () {
  "use strict";

  // Auto-submit the catalogue sort select.
  document.querySelectorAll("[data-autosubmit]").forEach(function (select) {
    select.addEventListener("change", function () {
      if (select.form) select.form.submit();
    });
  });

  // Keep the assistant scrolled to the latest message.
  var chatBody = document.querySelector("[data-scroll-bottom]");
  if (chatBody) {
    chatBody.scrollTop = chatBody.scrollHeight;
  }

  // Prompt chips insert the question and submit it straight away.
  document.querySelectorAll("[data-prompt]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      var form = document.querySelector(".chat-form");
      var textarea = form ? form.querySelector("textarea") : null;
      if (!form || !textarea) return;
      textarea.value = chip.getAttribute("data-prompt") || chip.textContent.trim();
      textarea.focus();
      if (typeof form.requestSubmit === "function") {
        form.requestSubmit();
      } else {
        form.submit();
      }
    });
  });

  // Close the mobile navbar after choosing a link.
  var navbarCollapse = document.getElementById("mainNav");
  if (navbarCollapse) {
    navbarCollapse.querySelectorAll("a.nav-link").forEach(function (link) {
      link.addEventListener("click", function () {
        if (window.bootstrap && navbarCollapse.classList.contains("show")) {
          window.bootstrap.Collapse.getOrCreateInstance(navbarCollapse).hide();
        }
      });
    });
  }

  // Live preview for the staff product image upload.
  var fileInput = document.querySelector('input[type="file"][name="image"]');
  var preview = document.querySelector(".preview-image");
  if (fileInput && preview) {
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file || !file.type.startsWith("image/")) return;
      var url = URL.createObjectURL(file);
      preview.innerHTML = "";
      preview.classList.remove("preview-empty");
      var img = document.createElement("img");
      img.src = url;
      img.alt = "Сонгосон зургийн урьдчилсан харагдац";
      img.className = "preview-image";
      img.style.marginTop = "0";
      preview.replaceWith(img);
      URL.revokeObjectURL(url);
    });
  }

  // Escape closes the open mobile menu.
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || !navbarCollapse) return;
    if (navbarCollapse.classList.contains("show") && window.bootstrap) {
      window.bootstrap.Collapse.getOrCreateInstance(navbarCollapse).hide();
    }
  });
})();
