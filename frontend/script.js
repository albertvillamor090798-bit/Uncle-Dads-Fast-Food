
const API_URL = "";
const API_BASE = "";

const VAT_RATE = 0.03;

const products = [
    { id: 1, name: "Uncle Dads Burger", price: 99, emoji: "🍔", image: "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=800" },
    { id: 2, name: "Cheese Burger with Fries", price: 119, emoji: "🍔", image: "https://images.unsplash.com/photo-1551782450-a2132b4ba21d?w=800&q=80"},
    { id: 3, name: "Chicken Meal", price: 149, emoji: "🍗", image: "https://images.unsplash.com/photo-1626082927389-6cd097cdc6ec?w=800" },
    { id: 4, name: "French Fries", price: 59, emoji: "🍟", image: "https://images.unsplash.com/photo-1573080496219-bb080dd4f877?w=800" },
    { id: 5, name: "Spaghetti", price: 89, emoji: "🍝", image: "https://images.unsplash.com/photo-1551892374-ecf8754cf8b0?w=800" },
    { id: 6, name: "Iced Tea", price: 39, emoji: "🥤", image: "https://images.unsplash.com/photo-1556679343-c7306c1976bc?w=800" },
    { id: 7, name: "Chicken Nuggets", price: 89, emoji: "🍗", image: "https://images.unsplash.com/photo-1562967914-608f82629710?w=800" },
    { id: 8, name: "Hotdog Sandwich", price: 69, emoji: "🌭", image: "https://images.unsplash.com/photo-1613482084286-41f25b486fa2?w=800&q=80"},
    { id: 9, name: "Onion Rings", price: 79, emoji: "🧅", image: "https://images.unsplash.com/photo-1639024471283-03518883512d?w=800" },
    { id: 10, name: "Chocolate Milkshake", price: 110, emoji: "🥤", image: "https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=800" }
];

let cart = [];
let deliveryLocations = [];
let currentReceipt = null;

const heroSlides = [
    { image: products[0].image, title: "Uncle Dads Burger", description: "Freshly prepared, delicious and satisfying." },
    { image: products[2].image, title: "Chicken Meal", description: "A tasty meal for every craving." },
    { image: products[3].image, title: "French Fries", description: "Crispy golden fries, perfect for sharing." },
    { image: products[9].image, title: "Chocolate Milkshake", description: "A sweet and creamy treat." }
];

let currentSlide = 0;
let carouselTimer = null;

document.addEventListener("DOMContentLoaded", () => {
    displayProducts();
    loadDeliveryLocations();
    loadDashboard();
    setupCarousel();
});

function peso(amount) {
    return "₱" + Number(amount || 0).toFixed(2);
}

function displayProducts() {
    const container = document.getElementById("product-list");
    if (!container) return;

    container.innerHTML = products.map(product => `
        <div class="product-card">
            <img src="${product.image}" alt="${product.name}"
                 onerror="this.style.display='none'">
            <div class="product-info">
                <h3>${product.emoji} ${product.name}</h3>
                <p>${peso(product.price)}</p>
                <button onclick="addToCart(${product.id})">Add to Cart</button>
            </div>
        </div>
    `).join("");
}

async function loadDeliveryLocations() {
    const select = document.getElementById("delivery-location");
    if (!select) {
        console.warn("Delivery location selector is missing from index.html.");
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/api/delivery-locations`);
        const data = await response.json();

        if (!response.ok) throw new Error(data.error || "Unable to load delivery locations.");

        deliveryLocations = data.locations || [];

        select.innerHTML = `
            <option value="">Select your delivery location</option>
            ${deliveryLocations.map(location => `
                <option value="${location.name}">
                    ${location.name} - ${peso(location.fee)}
                </option>
            `).join("")}
        `;

        select.addEventListener("change", updateCart);
        updateCart();
    } catch (error) {
        console.error("Delivery locations error:", error);
        select.innerHTML = `<option value="">Unable to load locations</option>`;
    }
}

function getDeliveryFee() {
    const select = document.getElementById("delivery-location");
    const selected = select?.value;
    const location = deliveryLocations.find(item => item.name === selected);
    return location ? Number(location.fee) : 0;
}

function getSubtotal() {
    return cart.reduce((total, item) => total + item.price * item.quantity, 0);
}

function getBill() {
    const subtotal = getSubtotal();
    const deliveryFee = getDeliveryFee();
    const taxableAmount = subtotal + deliveryFee;
    const vat = Math.round((taxableAmount * VAT_RATE + Number.EPSILON) * 100) / 100;

    return {
        subtotal,
        deliveryFee,
        vat,
        total: Math.round((taxableAmount + vat + Number.EPSILON) * 100) / 100
    };
}

function addToCart(id) {
    const product = products.find(item => item.id === id);
    if (!product) return;

    const existing = cart.find(item => item.id === id);

    if (existing) {
        existing.quantity++;
    } else {
        cart.push({ ...product, quantity: 1 });
    }

    updateCart();
}

function increaseQuantity(id) {
    const item = cart.find(item => item.id === id);
    if (item) item.quantity++;
    updateCart();
}

function decreaseQuantity(id) {
    const item = cart.find(item => item.id === id);
    if (!item) return;

    item.quantity--;

    if (item.quantity <= 0) {
        cart = cart.filter(product => product.id !== id);
    }

    updateCart();
}

function removeFromCart(id) {
    cart = cart.filter(item => item.id !== id);
    updateCart();
}

function updateCart() {
    const container = document.getElementById("cart-items");
    const count = cart.reduce((total, item) => total + item.quantity, 0);
    const bill = getBill();

    const headerCount = document.getElementById("cart-count");
    if (headerCount) headerCount.textContent = count;

    const summaryCount = document.getElementById("cart-count-summary");
    if (summaryCount) summaryCount.textContent = count;

    if (container) {
        if (cart.length === 0) {
            container.innerHTML = "<p>Your cart is currently empty.</p>";
        } else {
            container.innerHTML = cart.map(item => `
                <div class="cart-item">
                    <div>
                        <strong>${item.name}</strong>
                        <p>${peso(item.price)} each</p>
                    </div>
                    <div class="cart-controls">
                        <button onclick="decreaseQuantity(${item.id})">−</button>
                        <span>${item.quantity}</span>
                        <button onclick="increaseQuantity(${item.id})">+</button>
                        <button onclick="removeFromCart(${item.id})">Remove</button>
                    </div>
                    <strong>${peso(item.price * item.quantity)}</strong>
                </div>
            `).join("");
        }
    }

    const subtotalElement = document.getElementById("cart-subtotal");
    if (subtotalElement) subtotalElement.textContent = peso(bill.subtotal);

    const deliveryElement = document.getElementById("cart-delivery");
    if (deliveryElement) deliveryElement.textContent = peso(bill.deliveryFee);

    const vatElement = document.getElementById("cart-vat");
    if (vatElement) vatElement.textContent = peso(bill.vat);

    const totalElement = document.getElementById("cart-total");
    if (totalElement) totalElement.textContent = peso(bill.total);

    const checkoutButton = document.getElementById("checkout-button");
    if (checkoutButton) {
        checkoutButton.disabled = cart.length === 0 || !document.getElementById("delivery-location")?.value;
    }
}

async function checkout() {
    if (cart.length === 0) {
        alert("Please add products to your cart first.");
        return;
    }

    const locationSelect = document.getElementById("delivery-location");
    const deliveryLocation = locationSelect?.value;

    if (!deliveryLocation) {
        alert("Please select your delivery location.");
        locationSelect?.focus();
        return;
    }

    const button = document.getElementById("checkout-button");
    const message = document.getElementById("order-message");

    if (button) {
        button.disabled = true;
        button.textContent = "Processing...";
    }

    try {
        const orderItems = cart.map(item => ({
            id: item.id,
            quantity: item.quantity
        }));

        const response = await fetch(`${API_BASE}/api/checkout`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                items: orderItems,
                delivery_location: deliveryLocation
            })
        });

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.error || "Checkout failed.");
        }

        currentReceipt = {
            orderNumber: result.order_number,
            createdAt: result.created_at,
            items: cart.map(item => ({ ...item })),
            subtotal: Number(result.product_subtotal),
            deliveryLocation: result.delivery_location || deliveryLocation,
            deliveryFee: Number(result.delivery_fee),
            vat: Number(result.vat),
            total: Number(result.total)
        };

        cart = [];
        updateCart();
        displayReceipt(currentReceipt);
        if (message) message.textContent = "Order placed successfully!";
        await loadDashboard();

    } catch (error) {
        console.error("Checkout error:", error);
        if (message) message.textContent = error.message;
        alert(error.message);
    } finally {
        if (button) {
            button.textContent = "Place Order";
            updateCart();
        }
    }
}

function displayReceipt(receipt) {
    const section = document.getElementById("receipt-section");
    const content = document.getElementById("receipt-content");
    if (!section || !content) return;

    content.innerHTML = `
        <div class="receipt">
            <h2>UNCLE DAD'S FAST FOOD</h2>
            <h3>ORDER RECEIPT</h3>
            <p><strong>Order Number:</strong> ${receipt.orderNumber}</p>
            <p><strong>Date:</strong> ${new Date(receipt.createdAt).toLocaleString()}</p>
            <p><strong>Delivery Location:</strong> ${receipt.deliveryLocation}</p>
            <hr>
            ${receipt.items.map(item => `
                <div class="receipt-row">
                    <span>${item.name} × ${item.quantity}</span>
                    <span>${peso(item.price * item.quantity)}</span>
                </div>
            `).join("")}
            <hr>
            <div class="receipt-row"><span>Product Subtotal</span><strong>${peso(receipt.subtotal)}</strong></div>
            <div class="receipt-row"><span>Delivery Fee</span><strong>${peso(receipt.deliveryFee)}</strong></div>
            <div class="receipt-row"><span>VAT (3%)</span><strong>${peso(receipt.vat)}</strong></div>
            <hr>
            <div class="receipt-row receipt-total"><span>GRAND TOTAL</span><strong>${peso(receipt.total)}</strong></div>
            <p class="receipt-thanks">Thank you for ordering at Uncle Dad's!</p>
        </div>
    `;

    section.hidden = false;
    section.scrollIntoView({ behavior: "smooth" });
}

function printReceipt() {
    if (!currentReceipt) {
        alert("No receipt is available.");
        return;
    }
    window.print();
}

function startNewOrder() {
    currentReceipt = null;

    const section = document.getElementById("receipt-section");
    const message = document.getElementById("order-message");
    if (section) section.hidden = true;
    if (message) message.textContent = "";

    const locationSelect = document.getElementById("delivery-location");
    if (locationSelect) locationSelect.value = "";

    updateCart();
    document.getElementById("menu")?.scrollIntoView({ behavior: "smooth" });
}

async function loadDashboard() {
    try {
        const response = await fetch(`${API_BASE}/api/dashboard`);
        const data = await response.json();

        if (!response.ok) throw new Error(data.error || "Unable to load dashboard.");

        const orders = document.getElementById("total-orders");
        const sales = document.getElementById("total-sales");
        const items = document.getElementById("total-items-sold");

        if (orders) orders.textContent = data.total_orders ?? 0;
        if (sales) sales.textContent = peso(data.total_sales);
        if (items) items.textContent = data.total_items_sold ?? 0;

        displayOrderHistory(data.orders || []);
    } catch (error) {
        console.error("Dashboard error:", error);
    }
}

function displayOrderHistory(orders) {
    const container = document.getElementById("order-history");
    if (!container) return;

    if (!orders.length) {
        container.innerHTML = "<p>No orders yet.</p>";
        return;
    }

    container.innerHTML = orders.map(order => `
        <div class="order-history-item">
            <strong>${order.order_number}</strong>
            <span>${order.delivery_location || "Delivery"}</span>
            <span>${order.item_count} items</span>
            <strong>${peso(order.total)}</strong>
            <small>${new Date(order.created_at).toLocaleString()}</small>
        </div>
    `).join("");
}

// HERO PHOTO CAROUSEL
function setupCarousel() {
    const image = document.getElementById("hero-carousel-image");
    const title = document.getElementById("hero-carousel-title");
    const description = document.getElementById("hero-carousel-description");

    if (!image || !title || !description) {
        console.warn("Hero carousel elements are missing from index.html.");
        return;
    }

    showSlide(0);

    document.getElementById("carousel-next")?.addEventListener("click", nextSlide);
    document.getElementById("carousel-prev")?.addEventListener("click", previousSlide);

    let touchStartX = 0;

    const carousel = document.getElementById("hero-carousel");
    carousel?.addEventListener("touchstart", event => {
        touchStartX = event.changedTouches[0].screenX;
    }, { passive: true });

    carousel?.addEventListener("touchend", event => {
        const difference = event.changedTouches[0].screenX - touchStartX;
        if (Math.abs(difference) > 40) {
            difference < 0 ? nextSlide() : previousSlide();
        }
    }, { passive: true });

    carouselTimer = setInterval(nextSlide, 5000);
}

function showSlide(index) {
    currentSlide = (index + heroSlides.length) % heroSlides.length;

    const image = document.getElementById("hero-carousel-image");
    const title = document.getElementById("hero-carousel-title");
    const description = document.getElementById("hero-carousel-description");

    if (!image || !title || !description) return;

    image.src = heroSlides[currentSlide].image;
    image.alt = heroSlides[currentSlide].title;
    title.textContent = heroSlides[currentSlide].title;
    description.textContent = heroSlides[currentSlide].description;
}

function nextSlide() {
    showSlide(currentSlide + 1);
}

function previousSlide() {
    showSlide(currentSlide - 1);
}
