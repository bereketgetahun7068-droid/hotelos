const button = document.getElementById("hello");
if (button) {
  button.addEventListener("click", () => {
    document.getElementById("message").textContent = "JavaScript is working!";
  });
}
