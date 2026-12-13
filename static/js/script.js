/* Eco Smart AI Waste Management System - front-end helpers */
(function () {
    "use strict";

    /* ---------- Sidebar ---------- */
    function initSidebar() {
        var menuBtn = document.getElementById("menuBtn");
        var overlay = document.getElementById("sidebarOverlay");
        if (!menuBtn) return;

        menuBtn.addEventListener("click", function () {
            document.body.classList.toggle("sidebar-open");
        });
        if (overlay) {
            overlay.addEventListener("click", function () {
                document.body.classList.remove("sidebar-open");
            });
        }
        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape") {
                document.body.classList.remove("sidebar-open");
            }
        });
    }

    /* ---------- Flash messages ---------- */
    function initFlash() {
        document.querySelectorAll(".flash").forEach(function (flash) {
            var closeBtn = flash.querySelector(".flash-close");
            function dismiss() {
                flash.classList.add("hide");
                setTimeout(function () { flash.remove(); }, 420);
            }
            if (closeBtn) closeBtn.addEventListener("click", dismiss);
            setTimeout(dismiss, 6000);
        });
    }

    /* ---------- Upload preview ---------- */
    function initUpload() {
        var input = document.getElementById("imageInput");
        var dropzone = document.getElementById("dropzone");
        var preview = document.getElementById("imagePreview");
        var inner = document.getElementById("dropzoneInner");
        var meta = document.getElementById("fileMeta");
        var nameLabel = document.getElementById("fileName");
        var clearBtn = document.getElementById("clearFile");
        var error = document.getElementById("fileError");
        var form = document.getElementById("uploadForm");
        var submitBtn = document.getElementById("classifyBtn");
        if (!input || !dropzone) return;

        var allowed = ["image/png", "image/jpeg", "image/jpg", "image/gif", "image/webp"];
        var maxSize = 5 * 1024 * 1024;
        var objectUrl = null;

        function showError(message) {
            if (!error) return;
            error.textContent = message;
            error.hidden = !message;
        }

        function resetPreview() {
            if (objectUrl) {
                URL.revokeObjectURL(objectUrl);
                objectUrl = null;
            }
            if (preview) {
                preview.src = "";
                preview.hidden = true;
            }
            if (inner) inner.hidden = false;
            if (meta) meta.hidden = true;
            input.value = "";
            showError("");
        }

        function handleFile(file) {
            showError("");
            if (!file) return;
            if (allowed.indexOf(file.type) === -1) {
                showError("Please choose a PNG, JPG, JPEG, GIF or WEBP image.");
                input.value = "";
                return;
            }
            if (file.size > maxSize) {
                showError("This image is larger than 5 MB. Please choose a smaller file.");
                input.value = "";
                return;
            }
            objectUrl = URL.createObjectURL(file);
            preview.src = objectUrl;
            preview.hidden = false;
            inner.hidden = true;
            nameLabel.textContent = file.name + " · " + (file.size / 1024).toFixed(0) + " KB";
            meta.hidden = false;
        }

        input.addEventListener("change", function () {
            handleFile(input.files && input.files[0]);
        });

        ["dragenter", "dragover"].forEach(function (eventName) {
            dropzone.addEventListener(eventName, function (event) {
                event.preventDefault();
                dropzone.classList.add("dragover");
            });
        });
        ["dragleave", "drop"].forEach(function (eventName) {
            dropzone.addEventListener(eventName, function (event) {
                event.preventDefault();
                dropzone.classList.remove("dragover");
            });
        });
        dropzone.addEventListener("drop", function (event) {
            var files = event.dataTransfer && event.dataTransfer.files;
            if (files && files.length) {
                input.files = files;
                handleFile(files[0]);
            }
        });

        if (clearBtn) {
            clearBtn.addEventListener("click", function (event) {
                event.preventDefault();
                resetPreview();
            });
        }

        if (form) {
            form.addEventListener("submit", function (event) {
                if (!input.files || !input.files.length) {
                    event.preventDefault();
                    showError("Please choose a waste image before classifying.");
                    dropzone.scrollIntoView({ behavior: "smooth", block: "center" });
                    return;
                }
                if (submitBtn) {
                    submitBtn.disabled = true;
                    submitBtn.textContent = "Analysing image…";
                }
            });
        }
    }

    /* ---------- Canvas chart helpers ---------- */
    var pendingCharts = [];

    function prepareCanvas(id) {
        var canvas = document.getElementById(id);
        if (!canvas) return null;
        var rect = canvas.getBoundingClientRect();
        var width = Math.max(rect.width, 220);
        var height = Math.max(rect.height, 200);
        var dpr = window.devicePixelRatio || 1;
        canvas.width = Math.round(width * dpr);
        canvas.height = Math.round(height * dpr);
        var ctx = canvas.getContext("2d");
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, width, height);
        return { canvas: canvas, ctx: ctx, width: width, height: height };
    }

    function labelFor(text) {
        return String(text).charAt(0).toUpperCase() + String(text).slice(1);
    }

    function hexToRgba(hex, alpha) {
        var value = hex.replace("#", "");
        if (value.length === 3) {
            value = value.split("").map(function (c) { return c + c; }).join("");
        }
        var number = parseInt(value, 16);
        var r = (number >> 16) & 255;
        var g = (number >> 8) & 255;
        var b = number & 255;
        return "rgba(" + r + "," + g + "," + b + "," + alpha + ")";
    }

    function drawEmpty(ctx, width, height) {
        ctx.fillStyle = "#8ba296";
        ctx.font = "600 13px 'Segoe UI', sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("No data yet — classify some waste to see charts.", width / 2, height / 2);
    }

    function donut(id, labels, values, colors) {
        var setup = prepareCanvas(id);
        if (!setup) return;
        var ctx = setup.ctx, width = setup.width, height = setup.height;
        var total = values.reduce(function (sum, value) { return sum + value; }, 0);
        if (!total) {
            drawEmpty(ctx, width, height);
            return;
        }

        var compact = width < 470;
        var cx = compact ? width / 2 : width * 0.34;
        var cy = compact ? height * 0.3 : height / 2;
        var radius = Math.min(compact ? width * 0.24 : width * 0.26, compact ? height * 0.26 : height * 0.38);
        var thickness = Math.max(radius * 0.38, 18);
        var start = -Math.PI / 2;
        var gap = 0.018;

        values.forEach(function (value, index) {
            if (value <= 0) return;
            var angle = (value / total) * Math.PI * 2;
            ctx.beginPath();
            ctx.arc(cx, cy, radius, start + gap, start + angle - gap);
            ctx.strokeStyle = colors[index] || "#4caf50";
            ctx.lineWidth = thickness;
            ctx.lineCap = "butt";
            ctx.stroke();
            start += angle;
        });

        ctx.fillStyle = "#14532d";
        ctx.textAlign = "center";
        ctx.font = "800 24px 'Segoe UI', sans-serif";
        ctx.fillText(String(total), cx, cy + 2);
        ctx.fillStyle = "#6b7c71";
        ctx.font = "600 11px 'Segoe UI', sans-serif";
        ctx.fillText("scans", cx, cy + 20);

        var legendX = compact ? width * 0.06 : width * 0.62;
        var legendY = compact ? height * 0.56 : height / 2 - (labels.length * 11);
        var legendGap = compact ? 18 : 22;
        ctx.textAlign = "left";
        labels.forEach(function (label, index) {
            var value = values[index] || 0;
            var percent = total ? Math.round((value / total) * 100) : 0;
            ctx.beginPath();
            ctx.fillStyle = colors[index] || "#4caf50";
            ctx.arc(legendX, legendY + 4, 5, 0, Math.PI * 2);
            ctx.fill();
            ctx.fillStyle = "#33473a";
            ctx.font = "600 11px 'Segoe UI', sans-serif";
            ctx.fillText(labelFor(label) + " · " + value + " (" + percent + "%)", legendX + 14, legendY + 8);
            legendY += legendGap;
        });
    }

    function bars(id, labels, values, colors) {
        var setup = prepareCanvas(id);
        if (!setup) return;
        var ctx = setup.ctx, width = setup.width, height = setup.height;
        var max = Math.max.apply(null, values.concat([1]));
        var padding = { top: 22, right: 14, bottom: 42, left: 34 };
        var chartWidth = width - padding.left - padding.right;
        var chartHeight = height - padding.top - padding.bottom;
        var steps = Math.min(4, Math.max(1, max));

        ctx.font = "11px 'Segoe UI', sans-serif";
        for (var s = 0; s <= steps; s += 1) {
            var value = Math.round((max / steps) * s);
            var y = padding.top + chartHeight - (chartHeight * s) / steps;
            ctx.strokeStyle = "#eef5f0";
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(padding.left, y);
            ctx.lineTo(width - padding.right, y);
            ctx.stroke();
            ctx.fillStyle = "#8ba296";
            ctx.textAlign = "right";
            ctx.fillText(String(value), padding.left - 8, y + 4);
        }

        var slot = chartWidth / labels.length;
        var barWidth = Math.min(slot * 0.5, 52);
        labels.forEach(function (label, index) {
            var barHeight = max ? (values[index] / max) * chartHeight : 0;
            var x = padding.left + slot * index + (slot - barWidth) / 2;
            var y = padding.top + chartHeight - barHeight;
            var radius = Math.min(7, barHeight / 2);

            ctx.fillStyle = colors[index] || "#4caf50";
            ctx.beginPath();
            ctx.moveTo(x, y + barHeight);
            ctx.lineTo(x, y + radius);
            ctx.quadraticCurveTo(x, y, x + radius, y);
            ctx.lineTo(x + barWidth - radius, y);
            ctx.quadraticCurveTo(x + barWidth, y, x + barWidth, y + radius);
            ctx.lineTo(x + barWidth, y + barHeight);
            ctx.closePath();
            ctx.fill();

            ctx.fillStyle = "#14532d";
            ctx.font = "700 11px 'Segoe UI', sans-serif";
            ctx.textAlign = "center";
            if (values[index] > 0) ctx.fillText(String(values[index]), x + barWidth / 2, y - 6);

            ctx.fillStyle = "#6b7c71";
            ctx.font = "600 10.5px 'Segoe UI', sans-serif";
            var short = labelFor(label);
            if (short.length > 8 && width < 380) short = short.slice(0, 6) + "…";
            ctx.fillText(short, x + barWidth / 2, padding.top + chartHeight + 18);
        });

        ctx.strokeStyle = "#dbe8df";
        ctx.beginPath();
        ctx.moveTo(padding.left, padding.top + chartHeight);
        ctx.lineTo(width - padding.right, padding.top + chartHeight);
        ctx.stroke();
    }

    function line(id, labels, values, color) {
        var setup = prepareCanvas(id);
        if (!setup) return;
        var ctx = setup.ctx, width = setup.width, height = setup.height;
        var padding = { top: 22, right: 18, bottom: 38, left: 34 };
        var chartWidth = width - padding.left - padding.right;
        var chartHeight = height - padding.top - padding.bottom;
        var max = Math.max.apply(null, values.concat([1]));
        var steps = Math.min(4, Math.max(1, max));

        ctx.font = "11px 'Segoe UI', sans-serif";
        for (var s = 0; s <= steps; s += 1) {
            var value = Math.round((max / steps) * s);
            var y = padding.top + chartHeight - (chartHeight * s) / steps;
            ctx.strokeStyle = "#eef5f0";
            ctx.beginPath();
            ctx.moveTo(padding.left, y);
            ctx.lineTo(width - padding.right, y);
            ctx.stroke();
            ctx.fillStyle = "#8ba296";
            ctx.textAlign = "right";
            ctx.fillText(String(value), padding.left - 8, y + 4);
        }

        var points = values.map(function (value, index) {
            var x = labels.length === 1
                ? padding.left + chartWidth / 2
                : padding.left + (chartWidth * index) / (labels.length - 1);
            var y = padding.top + chartHeight - (value / max) * chartHeight;
            return { x: x, y: y };
        });

        // Area fill
        var gradient = ctx.createLinearGradient(0, padding.top, 0, padding.top + chartHeight);
        gradient.addColorStop(0, hexToRgba(color, 0.24));
        gradient.addColorStop(1, hexToRgba(color, 0.02));
        ctx.beginPath();
        ctx.moveTo(points[0].x, padding.top + chartHeight);
        points.forEach(function (point) { ctx.lineTo(point.x, point.y); });
        ctx.lineTo(points[points.length - 1].x, padding.top + chartHeight);
        ctx.closePath();
        ctx.fillStyle = gradient;
        ctx.fill();

        // Line
        ctx.beginPath();
        points.forEach(function (point, index) {
            if (index === 0) ctx.moveTo(point.x, point.y);
            else ctx.lineTo(point.x, point.y);
        });
        ctx.strokeStyle = color;
        ctx.lineWidth = 2.5;
        ctx.lineJoin = "round";
        ctx.stroke();

        // Points and labels
        points.forEach(function (point, index) {
            ctx.beginPath();
            ctx.arc(point.x, point.y, 4, 0, Math.PI * 2);
            ctx.fillStyle = "#ffffff";
            ctx.fill();
            ctx.lineWidth = 2.5;
            ctx.strokeStyle = color;
            ctx.stroke();

            ctx.fillStyle = "#14532d";
            ctx.font = "700 10.5px 'Segoe UI', sans-serif";
            ctx.textAlign = "center";
            ctx.fillText(String(values[index]), point.x, point.y - 10);

            ctx.fillStyle = "#6b7c71";
            ctx.font = "600 10px 'Segoe UI', sans-serif";
            var label = labels[index];
            if (labels.length > 4 && width < 520) label = label.split(" ")[0];
            ctx.fillText(label, point.x, padding.top + chartHeight + 20);
        });
    }

    function registerChart(type, id, labels, values, colors) {
        pendingCharts.push({ type: type, id: id, labels: labels, values: values, colors: colors });
        var draw = { donut: donut, bars: bars, line: line }[type];
        if (draw) draw(id, labels, values, colors);
    }

    var resizeTimer = null;
    window.addEventListener("resize", function () {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () {
            pendingCharts.forEach(function (chart) {
                var draw = { donut: donut, bars: bars, line: line }[chart.type];
                if (draw) draw(chart.id, chart.labels, chart.values, chart.colors);
            });
        }, 160);
    });

    window.EcoCharts = {
        donut: function (id, labels, values, colors) { registerChart("donut", id, labels, values, colors); },
        bars: function (id, labels, values, colors) { registerChart("bars", id, labels, values, colors); },
        line: function (id, labels, values, color) { registerChart("line", id, labels, values, color || "#2e7d32"); }
    };

    document.addEventListener("DOMContentLoaded", function () {
        initSidebar();
        initFlash();
        initUpload();
        // Charts are created after DOM ready so canvas sizes are correct.
        if (window.__ecoReadyCharts) {
            window.__ecoReadyCharts.forEach(function (chart) { registerChart.apply(null, chart); });
            window.__ecoReadyCharts = [];
        }
    });
})();
