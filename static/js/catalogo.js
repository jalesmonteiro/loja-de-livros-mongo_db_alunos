document.addEventListener("DOMContentLoaded", function () {
    const priceToggle = document.getElementById("usar_preco");
    const priceSlider = document.getElementById("preco");
    const priceDisplay = document.getElementById("preco-atual");

    if (!priceToggle || !priceSlider || !priceDisplay) {
        return;
    }

    function updatePriceFilter() {
        priceSlider.disabled = !priceToggle.checked;
        priceDisplay.textContent = Number(priceSlider.value).toLocaleString("pt-BR", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
        priceDisplay.textContent = "R$ " + priceDisplay.textContent;
    }

    priceToggle.addEventListener("change", updatePriceFilter);
    priceSlider.addEventListener("input", updatePriceFilter);
    updatePriceFilter();
});
