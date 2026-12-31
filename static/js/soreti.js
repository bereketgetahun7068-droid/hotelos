const btn = document.getElementById("menuBtn");
btn.addEventListener("click", () => {
  const open = document.getElementById("menu").classList.toggle("open");
  btn.setAttribute("aria-expanded", open);
});
document.querySelectorAll(".thumbs button").forEach((thumb) => {
  thumb.addEventListener("click", () => {
    thumb.closest(".room").querySelector(".main").style.backgroundImage = thumb.style.backgroundImage;
  });
});
document.querySelectorAll(".filters button").forEach((b) => b.addEventListener("click", () => {
  document.querySelectorAll(".shot").forEach((img) => {
    img.hidden = b.dataset.cat !== "all" && img.dataset.cat !== b.dataset.cat;
  });
}));
<script src="{% static 'js/soreti_lang.js' %}"></script>