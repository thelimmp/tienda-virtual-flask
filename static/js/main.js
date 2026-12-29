/* TechStore — Frontend Interactions (Theme, Toasts, AJAX Cart, Quick View) */

(function () {
    // 1. Toggle Light / Dark Mode
    const themeBtn = document.getElementById("themeToggle");
    const themeIcon = document.getElementById("themeIcon");

    function applyThemeIcon(theme) {
        if (!themeIcon) return;
        themeIcon.className = theme === "dark" ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";
    }

    const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
    applyThemeIcon(currentTheme);

    if (themeBtn) {
        themeBtn.addEventListener("click", () => {
            const next =
                document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
            document.documentElement.setAttribute("data-theme", next);
            try {
                localStorage.setItem("ts-theme", next);
            } catch (_e) {}
            applyThemeIcon(next);
        });
    }

    // 2. Toast helper
    window.showToast = function (message, variant = "success") {
        const container = document.getElementById("toastContainer");
        if (!container) return;

        const iconMap = {
            success: "bi-check-circle-fill text-success",
            danger: "bi-exclamation-triangle-fill text-danger",
            warning: "bi-exclamation-circle-fill text-warning",
            info: "bi-info-circle-fill text-info",
        };
        const icon = iconMap[variant] || iconMap.info;

        const el = document.createElement("div");
        el.className = "toast align-items-center border-0 show shadow-lg";
        el.setAttribute("role", "alert");
        el.style.background = "var(--ts-surface)";
        el.style.color = "var(--ts-text)";
        el.style.border = "1px solid var(--ts-border)";
        el.innerHTML = `
            <div class="d-flex">
                <div class="toast-body d-flex align-items-center gap-2">
                    <i class="bi ${icon}"></i>
                    <span>${escapeHtml(message)}</span>
                </div>
                <button type="button" class="btn-close me-2 m-auto" aria-label="Cerrar"></button>
            </div>
        `;
        el.querySelector(".btn-close").addEventListener("click", () => el.remove());
        container.appendChild(el);
        setTimeout(() => el.remove(), 3400);
    };

    function escapeHtml(text) {
        const div = document.createElement("div");
        div.textContent = text;
        return div.innerHTML;
    }

    // 3. Cart badge updater
    window.updateCartBadge = function (count) {
        const badge = document.getElementById("cartBadge");
        if (!badge) return;
        badge.textContent = count;
        badge.classList.remove("bump");
        void badge.offsetWidth;
        badge.classList.add("bump");
    };

    // 4. Add to cart via AJAX (delegated)
    document.addEventListener("click", async (e) => {
        const addBtn = e.target.closest(".js-add-cart");
        if (!addBtn) return;

        e.preventDefault();
        const productId = parseInt(addBtn.dataset.productoId, 10);
        if (!productId || addBtn.disabled) return;

        const originalHtml = addBtn.innerHTML;
        addBtn.disabled = true;
        addBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';

        try {
            const resp = await fetch("/api/carrito/agregar", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ producto_id: productId }),
            });
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showToast(data.error || "No se pudo agregar al carrito.", "warning");
            } else {
                updateCartBadge(data.carrito_count);
                showToast(data.mensaje || "Producto agregado al carrito.", "success");
            }
        } catch (_err) {
            showToast("Error de conexión al agregar el producto.", "danger");
        } finally {
            addBtn.disabled = false;
            addBtn.innerHTML = originalHtml;
        }
    });

    // 5. Quick View Modal
    const qvModalEl = document.getElementById("quickViewModal");
    let qvModal = null;
    if (qvModalEl && typeof bootstrap !== "undefined") {
        qvModal = new bootstrap.Modal(qvModalEl);
    }

    document.addEventListener("click", async (e) => {
        const trigger = e.target.closest(".js-quick-view");
        if (!trigger || !qvModal) return;

        const productId = parseInt(trigger.dataset.productoId, 10);
        if (!productId) return;

        try {
            const resp = await fetch(`/api/productos/${productId}`);
            const data = await resp.json();
            if (!resp.ok || !data.success) {
                showToast("No se pudo cargar el detalle del producto.", "danger");
                return;
            }
            const p = data.producto;
            document.getElementById("qvImage").src = p.imagen_url;
            document.getElementById("qvImage").alt = p.nombre;
            document.getElementById("qvCategory").textContent = p.categoria;
            document.getElementById("qvTitle").textContent = p.nombre;
            document.getElementById("qvRating").textContent = Number(p.rating).toFixed(1);
            document.getElementById("qvDesc").textContent = p.descripcion || "Sin descripción detallada.";
            document.getElementById("qvPrice").textContent = `$${Number(p.precio).toFixed(2)}`;

            const oldEl = document.getElementById("qvOldPrice");
            if (p.precio_anterior) {
                oldEl.textContent = `$${Number(p.precio_anterior).toFixed(2)}`;
                oldEl.classList.remove("d-none");
            } else {
                oldEl.classList.add("d-none");
            }

            const stockEl = document.getElementById("qvStock");
            if (p.stock <= 0) {
                stockEl.className = "ts-stock-pill ts-stock-out";
                stockEl.innerHTML = '<i class="bi bi-x-circle-fill"></i> Agotado';
            } else if (p.stock <= 5) {
                stockEl.className = "ts-stock-pill ts-stock-low";
                stockEl.innerHTML = `<i class="bi bi-exclamation-circle-fill"></i> ¡Últimas ${p.stock} unidades!`;
            } else {
                stockEl.className = "ts-stock-pill ts-stock-ok";
                stockEl.innerHTML = `<i class="bi bi-check-circle-fill"></i> ${p.stock} disponibles`;
            }

            const specsList = document.getElementById("qvSpecs");
            specsList.innerHTML = "";
            (p.specs_list || []).forEach((item) => {
                const li = document.createElement("li");
                li.className = "d-flex align-items-start gap-2 mb-1 small";
                li.innerHTML = `<i class="bi bi-check2 text-success mt-1"></i><span>${escapeHtml(item)}</span>`;
                specsList.appendChild(li);
            });

            const actionWrap = document.getElementById("qvAction");
            const isAdmin = actionWrap.dataset.isAdmin === "1";
            if (isAdmin) {
                actionWrap.innerHTML = `
                    <a href="/admin/productos/${p.id}/editar" class="btn btn-ts-primary w-100 py-2">
                        <i class="bi bi-pencil-square me-1"></i> Editar este producto
                    </a>
                `;
            } else if (p.stock <= 0) {
                actionWrap.innerHTML = `
                    <button type="button" class="btn btn-secondary w-100 py-2" disabled>
                        Producto agotado
                    </button>
                `;
            } else {
                actionWrap.innerHTML = `
                    <button type="button" class="btn btn-ts-primary w-100 py-2 js-add-cart" data-producto-id="${p.id}">
                        <i class="bi bi-bag-plus me-1"></i> Agregar al carrito
                    </button>
                `;
            }

            qvModal.show();
        } catch (_err) {
            showToast("Error al obtener detalles del producto.", "danger");
        }
    });
})();
