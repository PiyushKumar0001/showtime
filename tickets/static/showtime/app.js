document.querySelectorAll("[data-reveal]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.reveal);
    const concealed = input.type === "password";
    input.type = concealed ? "text" : "password";
    button.textContent = concealed ? "Hide" : "Show";
    button.setAttribute("aria-label", button.textContent + " " + input.labels[0].textContent);
  });
});

const seatForm = document.querySelector("[data-seat-form]");
if (seatForm) {
  const selected = () => Array.from(seatForm.querySelectorAll("input[name=seats]:checked"));
  const status = seatForm.querySelector("[data-seat-status]");
  function update() {
    const seats = selected();
    seatForm.querySelector("[data-selected]").textContent = seats.map(s => s.dataset.seat).join(", ") || "Choose seats";
    seatForm.querySelector("[data-total]").textContent = new Intl.NumberFormat("en-IN", {
      style: "currency", currency: "INR", maximumFractionDigits: 2, minimumFractionDigits: 0
    }).format(seats.length * Number(seatForm.dataset.price));
  }
  seatForm.addEventListener("change", event => {
    status.textContent = "";
    if (selected().length > 8) {
      event.target.checked = false;
      status.textContent = "Choose up to eight seats in one booking.";
    }
    update();
  });
  seatForm.addEventListener("submit", event => {
    if (!selected().length) {
      event.preventDefault();
      status.textContent = "Choose at least one seat.";
    }
  });
  update();
}
