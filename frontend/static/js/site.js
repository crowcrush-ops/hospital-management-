(function () {
  const preferredDate = document.getElementById("preferredDate");
  if (preferredDate) {
    const today = new Date();
    const localDate = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
      .toISOString()
      .split("T")[0];
    preferredDate.min = localDate;
  }
})();

document.addEventListener("DOMContentLoaded", function () {
  const doctorSelect = document.querySelector('select[name="doctor_id"]');
  const dateSelect = document.querySelector('select[name="preferred_date"]');
  const timeSelect = document.querySelector('select[name="preferred_time"]');

  if (!doctorSelect || !dateSelect || !timeSelect) return;

  function setOptions(select, options, placeholder) {
    select.innerHTML = "";
    const empty = document.createElement("option");
    empty.value = "";
    empty.textContent = placeholder;
    select.appendChild(empty);
    options.forEach(function (option) {
      const element = document.createElement("option");
      element.value = option.value;
      element.textContent = option.label;
      select.appendChild(element);
    });
  }

  async function loadAvailability(loadSlots) {
    const doctorId = doctorSelect.value;
    if (!doctorId) {
      setOptions(dateSelect, [], "Select a doctor first");
      setOptions(timeSelect, [], "Select a date first");
      return;
    }
    const dateValue = dateSelect.value;
    const url = "/api/doctors/" + encodeURIComponent(doctorId) + "/availability" +
      (loadSlots && dateValue ? "?date=" + encodeURIComponent(dateValue) : "");
    try {
      const response = await fetch(url);
      const data = await response.json();
      if (loadSlots) {
        setOptions(timeSelect, data.slots, "Select an available time");
      } else {
        setOptions(dateSelect, data.dates, "Select an available date");
        setOptions(timeSelect, [], "Select a date first");
      }
    } catch (error) {
      setOptions(dateSelect, [], "Availability unavailable");
      setOptions(timeSelect, [], "Availability unavailable");
    }
  }

  doctorSelect.addEventListener("change", function () {
    loadAvailability(false);
  });
  dateSelect.addEventListener("change", function () {
    loadAvailability(true);
  });

  if (doctorSelect.value) {
    loadAvailability(false);
  }
});
