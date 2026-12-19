var cartName = "lisaPharmacyCart";

// Read saved products from the browser.
function getCart() {
    var savedCart = localStorage.getItem(cartName);
    if (savedCart) {
        return JSON.parse(savedCart);
    }
    return [];
}

// Save products in the browser.
function saveCart(cart) {
    localStorage.setItem(cartName, JSON.stringify(cart));
    showCartCount();
}

// Format a price as Ugandan shillings.
function formatUGX(amount) {
    return "UGX " + Number(amount).toLocaleString("en-UG");
}

// Show the number of cart products.
function showCartCount() {
    var cart = getCart();
    var count = 0;

    for (var i = 0; i < cart.length; i++) {
        count = count + cart[i].quantity;
    }

    var cartNumbers = document.querySelectorAll("#cartCount");
    for (var c = 0; c < cartNumbers.length; c++) {
        cartNumbers[c].textContent = count;
    }
}

// Show a small message when a product is added.
function showCartMessage(message) {
    var toast = document.querySelector(".cart-toast");

    if (!toast) {
        toast = document.createElement("div");
        toast.className = "cart-toast";
        document.body.appendChild(toast);
    }

    toast.textContent = message;
    toast.className = "cart-toast show";

    window.setTimeout(function () {
        toast.className = "cart-toast";
    }, 1800);
}

// Add a product button.
var addButtons = document.querySelectorAll(".add-cart");
for (var i = 0; i < addButtons.length; i++) {
    addButtons[i].addEventListener("click", function () {
        var cart = getCart();
        var name = this.getAttribute("data-name");
        var price = Number(this.getAttribute("data-price"));
        var found = false;

        for (var c = 0; c < cart.length; c++) {
            if (cart[c].name == name) {
                cart[c].quantity = cart[c].quantity + 1;
                found = true;
            }
        }

        if (found == false) {
            cart.push({
                name: name,
                price: price,
                quantity: 1
            });
        }

        saveCart(cart);
        showCartMessage(name + " added to cart");

        var oldText = this.innerHTML;
        this.innerHTML = "Added";
        this.disabled = true;

        var button = this;
        window.setTimeout(function () {
            button.innerHTML = oldText;
            button.disabled = false;
        }, 900);
    });
}

// Make the navigation open and close on a small screen.
var nav = document.querySelector(".site-nav, nav.nav");
if (nav) {
    var navContainer = nav.querySelector(".container") || nav;
    var navLinks = nav.querySelector(".nav-links");
    var menuButton = document.createElement("button");

    menuButton.className = "nav-toggle";
    menuButton.type = "button";
    menuButton.innerHTML = "Menu";
    menuButton.setAttribute("aria-label", "Open navigation");
    if (navContainer === nav) {
        nav.appendChild(menuButton);
    } else {
        navContainer.insertBefore(menuButton, navLinks);
    }

    menuButton.addEventListener("click", function () {
        nav.classList.toggle("nav-open");
    });
}

// Search for products on the shop page.
var searchInput = document.getElementById("shopSearch");
if (searchInput) {
    searchInput.addEventListener("input", function () {
        var searchText = searchInput.value.toLowerCase();
        var productCards = document.querySelectorAll(".product-card");
        var found = 0;

        for (var i = 0; i < productCards.length; i++) {
            var cardText = productCards[i].textContent.toLowerCase();
            var column = productCards[i].closest("[class*='col-']");

            if (cardText.indexOf(searchText) >= 0) {
                column.style.display = "";
                found = found + 1;
            } else {
                column.style.display = "none";
            }
        }

        var status = document.getElementById("shopSearchStatus");
        if (status) {
            status.textContent = found + " products found";
        }
    });
}

showCartCount();
