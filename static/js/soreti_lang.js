// English: [Afaan Oromoo, Amharic]
const words = {
  "Home": ["Mana", "መነሻ"],
  "Rooms & Suites": ["Kutaalee", "ክፍሎች"],
  "Dining": ["Nyaata", "ምግብ"],
  "Facilities & Services": ["Tajaajiloota", "አገልግሎቶች"],
  "Special Offers": ["Kennaa Addaa", "ልዩ ቅናሾች"],
  "Gallery": ["Suuraawwan", "ፎቶዎች"],
  "About Us": ["Waa'ee Keenya", "ስለ እኛ"],
  "Contact Us": ["Nu Quunnamaa", "ያግኙን"],
  "Login": ["Seeni", "ይግቡ"],
  "My Bookings": ["Qabannoo Koo", "የእኔ ቦታ ማስያዣዎች"],
  "Book Now": ["Amma Qabadhu", "አሁን ይያዙ"],
  "Book Your Stay": ["Turtii Keessan Qabadhaa", "ቆይታዎን ይያዙ"],
  "Explore Rooms": ["Kutaalee Ilaalaa", "ክፍሎችን ይመልከቱ"],
  "Your Comfort, Our Priority.": ["Mijaa'inni Keessan Dursa Keenya.", "ምቾትዎ ቅድሚያችን ነው።"],
  "Welcome to Soreti International Hotel in Bedele, Oromia.": ["Gara Hoteela Sooreettii Beddelleetti baga nagaan dhuftan.", "በበደሌ ወደሚገኘው ሶሬቲ ሆቴል እንኳን ደህና መጡ።"],
  "Check-in": ["Guyyaa Seensaa", "መግቢያ ቀን"],
  "Check-out": ["Guyyaa Ba'umsaa", "መውጫ ቀን"],
  "Adults": ["Ga'eessota", "አዋቂዎች"],
  "Children": ["Daa'imman", "ልጆች"],
  "Rooms": ["Kutaalee", "ክፍሎች"],
  "Search availability": ["Kutaa Banaa Barbaadi", "ክፍት ክፍል ፈልግ"],
  "Welcome to our hotel": ["Baga Nagaan Dhuftan", "እንኳን ደህና መጡ"],
  "Featured rooms and suites": ["Kutaalee Filatamoo", "ተመራጭ ክፍሎች"],
  "Why choose us": ["Maaliif Nu Filattu", "ለምን እኛን ይመርጣሉ"],
  "Hotel facilities": ["Tajaajiloota Hoteelaa", "የሆቴሉ አገልግሎቶች"],
  "Special offers": ["Kennaa Addaa", "ልዩ ቅናሾች"],
  "What our guests say": ["Yaada Keessummootaa", "የእንግዶች አስተያየት"],
  "Find us": ["Eessatti Nu Argattu", "የት እንገኛለን"],
  "Get directions": ["Kallattii Argadhu", "አቅጣጫ ያግኙ"],
  "Subscribe": ["Galmaa'i", "ይመዝገቡ"],
  "Guest services": ["Tajaajila Keessummaa", "የእንግዳ አገልግሎት"],
  "Contact": ["Teessoo", "አድራሻ"],
  "Send": ["Ergi", "ላክ"],
  "Continue": ["Itti Fufi", "ቀጥል"],
  "Sign in": ["Seeni", "ይግቡ"],
  "Email": ["Imeelii", "ኢሜይል"],
  "Chat With Us": ["Nu Haasofsiisaa", "ያነጋግሩን"],
};

const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
const texts = [];
while (walker.nextNode()) {
  const node = walker.currentNode;
  if (!node.parentElement.closest("script, style, #lang")) {
    texts.push([node, node.nodeValue]);
  }
}

function translate(lang) {
  const i = { om: 0, am: 1 }[lang];
  texts.forEach(([node, english]) => {
    const found = words[english.trim().replace(/\s+/g, " ")];
    node.nodeValue = found && i !== undefined ? english.replace(english.trim(), found[i]) : english;
  });
  document.documentElement.lang = lang;
}

const picker = document.getElementById("lang");
try { picker.value = localStorage.getItem("lang") || "en"; } catch (e) {}
translate(picker.value);
picker.addEventListener("change", () => {
  try { localStorage.setItem("lang", picker.value); } catch (e) {}
  translate(picker.value);
});