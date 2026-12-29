/* Small helpers for provider forms: dependent dropdowns and repeatable rows. */
(function () {
    "use strict";

    // Hide options that do not belong to the selected parent value.
    function filterOptions(source, target, key) {
        if (!source || !target) return;
        var value = source.value;
        Array.from(target.options).forEach(function (option) {
            if (!option.value) return; // keep the placeholder option
            option.hidden = option.dataset[key] !== value;
        });
        var selected = target.selectedOptions[0];
        if (selected && selected.hidden) {
            target.value = "";
        }
    }

    function setupLocationSelects() {
        var province = document.getElementById("province_id");
        var district = document.getElementById("district_id");
        var municipality = document.getElementById("municipality_id");

        if (province && district) {
            province.addEventListener("change", function () {
                filterOptions(province, district, "provinceId");
                filterOptions(district, municipality, "districtId");
            });
        }
        if (district) {
            district.addEventListener("change", function () {
                filterOptions(district, municipality, "districtId");
            });
        }
        // Filter once when the page loads, so old selections stay valid.
        filterOptions(province, district, "provinceId");
        filterOptions(district, municipality, "districtId");
    }

    // Clone a <template> row into a table body (rooms or routes).
    function addRow(containerId, templateId) {
        var container = document.getElementById(containerId);
        var template = document.getElementById(templateId);
        if (!container || !template) return;
        container.appendChild(template.content.firstElementChild.cloneNode(true));
    }

    document.addEventListener("click", function (event) {
        var addButton = event.target.closest("[data-add-row]");
        if (addButton) {
            addRow(addButton.dataset.addRow, addButton.dataset.template);
            return;
        }
        var removeButton = event.target.closest(".remove-row");
        if (removeButton) {
            var row = removeButton.closest("tr");
            if (row) row.remove();
        }
    });

    document.addEventListener("DOMContentLoaded", function () {
        setupLocationSelects();

        // Start with one empty row when there are no rows yet.
        [
            ["roomRows", "roomRowTemplate"],
            ["routeRows", "routeRowTemplate"]
        ].forEach(function (pair) {
            var container = document.getElementById(pair[0]);
            if (container && container.children.length === 0) {
                addRow(pair[0], pair[1]);
            }
        });
    });
})();
