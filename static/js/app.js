function toggleSidebar() {
    document.querySelector(".sidebar").classList.toggle("open");
}

document.addEventListener("DOMContentLoaded", () => {
    const dateInput = document.getElementById("bookingDate");
    if (dateInput && !dateInput.value) {
        const today = new Date();
        const local = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
            .toISOString().split("T")[0];
        dateInput.value = local;
        dateInput.min = local;
    }

    const search = document.getElementById("roomSearch");
    const capacity = document.getElementById("capacityFilter");
    const cards = document.querySelectorAll(".searchable-room");

    function filterRooms() {
        const q = (search?.value || "").toLowerCase();
        const cap = Number(capacity?.value || 0);

        cards.forEach(card => {
            const name = card.dataset.name || "";
            const roomCap = Number(card.dataset.capacity || 0);
            const matchesName = name.includes(q);
            const matchesCapacity = !cap || roomCap <= cap;
            card.style.display = matchesName && matchesCapacity ? "" : "none";
        });
    }

    search?.addEventListener("input", filterRooms);
    capacity?.addEventListener("change", filterRooms);
});
