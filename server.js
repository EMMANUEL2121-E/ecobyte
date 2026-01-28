const express = require('express');
const mongoose = require('mongoose');
const cors = require('cors');
const bodyParser = require('body-parser');

// Import Models
const { Restaurant, Customer, FoodItem } = require('./models');

const app = express();
const PORT = 8081;

// Middleware
app.use(cors()); // Allow frontend to talk to backend
app.use(bodyParser.json());

// --- DATABASE CONNECTION ---
// Replace 'food_waste_app' with your preferred database name
mongoose.connect('mongodb://127.0.0.1:27017/food_waste_app', {
    useNewUrlParser: true,
    useUnifiedTopology: true
}).then(() => console.log('✅ MongoDB Connected'))
  .catch(err => console.log('❌ DB Connection Error:', err));


// --- API ROUTES ---

// 1. Restaurant Registration
app.post('/api/restaurant/signup', async (req, res) => {
    try {
        const { restName, ownerName, mobile, location, license, fssai } = req.body;
        
        // Generate Mock Credentials (as per your logic)
        const generatedId = restName.substring(0, 3).toUpperCase() + Math.floor(Math.random() * 1000);
        const generatedPass = 'pass' + Math.floor(Math.random() * 1000);

        const newRestaurant = new Restaurant({
            restName, ownerName, mobile, location, license, fssai,
            loginId: generatedId,
            password: generatedPass
        });

        await newRestaurant.save();
        
        res.json({ 
            success: true, 
            message: 'Restaurant Registered!', 
            credentials: { loginId: generatedId, password: generatedPass } 
        });

    } catch (error) {
        res.status(500).json({ success: false, message: 'Error registering restaurant', error });
    }
});

// 2. Restaurant Login
app.post('/api/restaurant/login', async (req, res) => {
    try {
        const { loginId, password } = req.body;
        const restaurant = await Restaurant.findOne({ loginId, password });

        if (restaurant) {
            res.json({ success: true, user: restaurant });
        } else {
            res.status(401).json({ success: false, message: 'Invalid Credentials' });
        }
    } catch (error) {
        res.status(500).json({ success: false, message: 'Login Error', error });
    }
});

// 3. Customer Signup
app.post('/api/customer/signup', async (req, res) => {
    try {
        const { name, mobile, location } = req.body;
        
        // Check if mobile already exists
        const existing = await Customer.findOne({ mobile });
        if (existing) return res.status(400).json({ success: false, message: 'Mobile already registered' });

        const newCustomer = new Customer({ name, mobile, location });
        await newCustomer.save();

        res.json({ success: true, message: 'Customer Registered!' });
    } catch (error) {
        res.status(500).json({ success: false, message: 'Signup Error', error });
    }
});

// 4. Customer Login (Mobile Number Only)
app.post('/api/customer/login', async (req, res) => {
    try {
        const { mobile } = req.body;
        const customer = await Customer.findOne({ mobile });

        if (customer) {
            res.json({ success: true, user: customer });
        } else {
            res.status(404).json({ success: false, message: 'Mobile number not found. Please register.' });
        }
    } catch (error) {
        res.status(500).json({ success: false, message: 'Login Error', error });
    }
});

// 5. Add Food Item
app.post('/api/food/add', async (req, res) => {
    try {
        const { name, price, originalPrice, expiry, restaurantId, restaurantName } = req.body;
        
        const newFood = new FoodItem({
            name, price, originalPrice, expiry, restaurantId, restaurantName
        });

        await newFood.save();
        res.json({ success: true, message: 'Food Listed Successfully!' });
    } catch (error) {
        res.status(500).json({ success: false, message: 'Error adding food', error });
    }
});

// 6. Get All Food Items (For Customers)
app.get('/api/food/all', async (req, res) => {
    try {
        // In a real app, you would filter by location here using geospatial queries
        // For mini-project, we return all active items
        const foodItems = await FoodItem.find({ isAvailable: true }).sort({ createdAt: -1 });
        res.json(foodItems);
    } catch (error) {
        res.status(500).json({ success: false, message: 'Error fetching food', error });
    }
});


// Start Server
app.listen(PORT, () => {
    console.log(`🚀 Server running on http://localhost:${PORT}`);
});