from flask import Flask, render_template, request, jsonify, session
import requests
import json
import re

app = Flask(__name__)
app.secret_key = 'sridharpalanisamy'  # Change this to a secure secret key

# Walgreens Product API Configuration
WALGREENS_API_URL = "https://www.walgreens.com/productapi/v1/products"

def fetch_product_suggestions():
    """Fetch product suggestions from Walgreens RVI API"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Referer': 'https://www.walgreens.com/'
        }
        
        # Using the RVI endpoint for suggestions
        response = requests.get(
            "https://www.walgreens.com/productsearch/v1/products/(RVI)",
            headers=headers,
            timeout=10
        )
        response.raise_for_status()
        data = response.json()
        
        suggestions = []
        
        # First, extract from productList (simpler format with product URLs)
        if 'productList' in data:
            for product in data['productList']:
                product_info = product.get('productInfo', {})
                price_info = product.get('priceInfo', {})
                
                # Get the full product details from the products array if available
                full_product_info = None
                if 'products' in data:
                    for full_product in data['products']:
                        full_prod_info = full_product.get('productInfo', {})
                        if full_prod_info.get('prodId') == product_info.get('prodId'):
                            full_product_info = full_prod_info
                            break
                
                # Get the best available image URL
                image_url = None
                
                # First try: from productList
                if product_info.get('productImageUrl'):
                    image_url = product_info.get('productImageUrl')
                # Second try: from full product info
                elif full_product_info and full_product_info.get('imageUrl'):
                    image_url = full_product_info.get('imageUrl')
                # Third try: from full product info imageUrl450
                elif full_product_info and full_product_info.get('imageUrl450'):
                    image_url = full_product_info.get('imageUrl450')
                
                # Ensure image URL has proper protocol
                if image_url and image_url.startswith('//'):
                    image_url = f"https:{image_url}"
                elif image_url and not image_url.startswith('http'):
                    image_url = f"https://pics.walgreens.com{image_url}"
                
                # Get availability status - prefer full product info if available
                availability = 'unknown'
                if full_product_info:
                    availability = full_product_info.get('storeInv', 'unknown')
                
                # Get rating from full product info
                rating = None
                review_count = None
                if full_product_info:
                    rating = full_product_info.get('averageRating')
                    review_count = full_product_info.get('reviewCount')
                
                suggestion = {
                    'id': product_info.get('prodId', ''),
                    'name': product_info.get('title', ''),
                    'display_name': product_info.get('title', ''),
                    'image_url': image_url,  # Use the properly formatted image URL
                    'price': price_info.get('regularPrice', 'N/A'),
                    'unit_price': price_info.get('unitPrice', ''),
                    'unit_price_size': price_info.get('unitPriceSize', ''),
                    'product_url': f"https://www.walgreens.com{product.get('productUrl', '')}",
                    'size': product_info.get('sizeCount', '').strip(),
                    'quicklook_url': f"https://www.walgreens.com{product_info.get('quicklookURL', '')}",
                    'brand': full_product_info.get('subBrandName', '') if full_product_info else '',
                    'rating': rating,
                    'review_count': review_count,
                    'upc': full_product_info.get('upc', '') if full_product_info else '',
                    'category': 'N/A',
                    'availability': availability,
                    'product_type': full_product_info.get('productType', '') if full_product_info else ''
                }
                
                if suggestion['id']:  # Only add if we have an ID
                    suggestions.append(suggestion)
        
        # If we don't have enough suggestions from productList, try products array
        if len(suggestions) < 4 and 'products' in data:
            for full_product in data['products']:
                full_prod_info = full_product.get('productInfo', {})
                price_info = full_prod_info.get('priceInfo', {})
                
                # Check if this product is already in suggestions
                if not any(s['id'] == full_prod_info.get('prodId') for s in suggestions):
                    # Get the best available image URL
                    image_url = None
                    
                    # Try multiple image sources
                    if full_prod_info.get('imageUrl'):
                        image_url = full_prod_info.get('imageUrl')
                    elif full_prod_info.get('imageUrl450'):
                        image_url = full_prod_info.get('imageUrl450')
                    elif full_prod_info.get('imageUrl50'):
                        image_url = full_prod_info.get('imageUrl50')
                    
                    # Ensure image URL has proper protocol
                    if image_url and image_url.startswith('//'):
                        image_url = f"https:{image_url}"
                    elif image_url and not image_url.startswith('http'):
                        image_url = f"https://pics.walgreens.com{image_url}"
                    
                    suggestion = {
                        'id': full_prod_info.get('prodId', ''),
                        'name': full_prod_info.get('productDisplayName', full_prod_info.get('productName', '')),
                        'display_name': full_prod_info.get('productDisplayName', ''),
                        'image_url': image_url,
                        'price': price_info.get('regularPrice', 'N/A'),
                        'unit_price': full_prod_info.get('unitPrice', ''),
                        'unit_price_size': full_prod_info.get('unitPriceSize', ''),
                        'brand': full_prod_info.get('subBrandName', ''),
                        'rating': full_prod_info.get('averageRating', ''),
                        'review_count': full_prod_info.get('reviewCount', ''),
                        'upc': full_prod_info.get('upc', ''),
                        'category': 'N/A',
                        'availability': full_prod_info.get('storeInv', 'unknown'),
                        'product_type': full_prod_info.get('productType', ''),
                        'product_url': f"https://www.walgreens.com{full_prod_info.get('productURL', '')}",
                        'quicklook_url': f"https://www.walgreens.com{full_prod_info.get('quicklookURL', '')}",
                        'size': full_prod_info.get('productSize', '').strip()
                    }
                    
                    if suggestion['id']:
                        suggestions.append(suggestion)
                
                if len(suggestions) >= 8:  # Limit to 8 suggestions
                    break
        
        # Filter out products without images (optional - you can remove this if you want to show all)
        suggestions_with_images = [s for s in suggestions if s.get('image_url')]
        
        # If we have fewer than 4 products with images, add some without images
        if len(suggestions_with_images) < 4:
            # Add products without images to reach minimum
            suggestions_without_images = [s for s in suggestions if not s.get('image_url')]
            suggestions = suggestions_with_images + suggestions_without_images[:4 - len(suggestions_with_images)]
        else:
            suggestions = suggestions_with_images[:8]
        
        return suggestions
        
    except Exception as e:
        print(f"Error fetching suggestions: {e}")
        # Return sample data if API fails
        return get_sample_suggestions()
    
def get_sample_suggestions():
    """Return sample suggestions if API fails"""
    return [
        {
            'id': 'prod6255713',
            'name': 'Walgreens Adults 50+ Eye Health Mini Softgels (90 days)',
            'display_name': 'Adults 50+ Eye Health Mini Softgels (90 days)',
            'image_url': 'https://pics.walgreens.com/prodimg/553233/155.jpg',
            'price': '$19.99',
            'unit_price': '$0.22',
            'unit_price_size': 'ea',
            'brand': 'Walgreens',
            'rating': '4.5',
            'review_count': '166',
            'category': 'Health & Wellness',
            'availability': 'instock',
            'size': '90 ea'
        },
        {
            'id': 'prod4093553',
            'name': 'Acuvue Oasys for Astigmatism, 6 pack',
            'display_name': 'Acuvue Oasys for Astigmatism, 6 pack',
            'image_url': 'https://pics.walgreens.com/prodimg/193685/155.jpg',
            'price': '$68.99',
            'brand': 'Acuvue',
            'rating': '4.5',
            'review_count': '2500',
            'category': 'Contact Lenses',
            'availability': 'instock',
            'size': '1.0 Box'
        },
        {
            'id': 'prod6017176',
            'name': '1-Day Acuvue MOIST 90Pk',
            'display_name': '1-Day Acuvue MOIST 90Pk',
            'image_url': 'https://pics.walgreens.com/prodimg/249835/155.jpg',
            'price': '$102.99',
            'brand': 'Acuvue',
            'rating': '4.6',
            'review_count': '2348',
            'category': 'Contact Lenses',
            'availability': 'instock',
            'size': '1.0 Box'
        },
        {
            'id': 'prod6258783',
            'name': 'Acuvue Oasys with Hydraclear Plus Technology, 12 pack',
            'display_name': 'Acuvue Oasys with Hydraclear Plus Technology, 12 pack',
            'image_url': 'https://pics.walgreens.com/prodimg/528844/155.jpg',
            'price': '$97.99',
            'brand': 'Acuvue',
            'rating': '4.5',
            'review_count': '1664',
            'category': 'Contact Lenses',
            'availability': 'instock',
            'size': '1.0 Box'
        }
    ]

def fetch_product(product_id):
    """Fetch product data from Walgreens Product API"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json',
            'Referer': 'https://www.walgreens.com/'
        }
        
        params = {
            'productId': product_id
        }
        
        response = requests.get(WALGREENS_API_URL, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        return extract_product_info(data)
        
    except Exception as e:
        print(f"Error fetching product: {e}")
        return None

def clean_html(text):
    """Clean HTML tags from text"""
    if not text:
        return ""
    # Remove HTML tags
    clean = re.compile('<.*?>')
    return re.sub(clean, '', text)

def extract_product_info(product_data):
    """Extract useful information from the Walgreens API response"""
    try:
        # Extract basic product info
        product_info = product_data.get('productInfo', {})
        price_info = product_data.get('priceInfo', {})
        inventory_info = product_data.get('inventory', {})
        prod_details = product_data.get('prodDetails', {})
        
        # Extract description from sections
        description = ""
        quick_view = ""
        for section in prod_details.get('section', []):
            if 'description' in section:
                description = section['description'].get('productDesc', '')
                quick_view = section['description'].get('quickView', '')
                break
        
        # Extract reviews info
        reviews_info = {}
        for section in prod_details.get('section', []):
            if 'reviews' in section:
                reviews_info = section['reviews']
                break
        
        # Extract offers
        offers = []
        for offer in prod_details.get('OfferList', []):
            if offer.get('type') not in ['VitaminAngels']:  # Skip non-promotional offers
                offers.append({
                    'title': offer.get('title', ''),
                    'desc': offer.get('desc', '')
                })
        
        # Extract main image from film strip
        main_image = product_info.get('productImageUrl', '')
        if not main_image and 'filmStripUrl' in product_info and product_info['filmStripUrl']:
            first_image = product_info['filmStripUrl'][0]
            main_image = first_image.get('zoomImageUrl1', '') or first_image.get('largeImageUrl1', '')
        
        # Ensure image URL has proper protocol
        if main_image and main_image.startswith('//'):
            main_image = f'https:{main_image}'
        
        product = {
            # Basic Information
            "id": product_info.get('productId', ''),
            "name": product_info.get('title', 'N/A'),
            "display_name": product_info.get('displayName', 'N/A'),
            "brand": product_info.get('brandName', 'N/A'),
            
            # Images
            "image_url": main_image,
            "film_strip_urls": product_info.get('filmStripUrl', []),
            
            # Pricing
            "regular_price": price_info.get('regularPrice', 'N/A'),
            "unit_price": price_info.get('unitPrice', ''),
            "unit_price_size": price_info.get('unitPriceSize', ''),
            "employee_price": price_info.get('emplregularPrice', ''),
            
            # Promotions & Offers
            "offers": offers,
            "rebate_offers": price_info.get('rebateOffers', {}),
            "rule_message": price_info.get('ruleMessage', {}),
            
            # Description
            "description": clean_html(description),
            "quick_view": clean_html(quick_view),
            
            # Inventory & Availability
            "upc": inventory_info.get('upc', ''),
            "size_count": product_info.get('sizeCount', ''),
            "ship_available": inventory_info.get('shipAvailable', False),
            "pickup_available": inventory_info.get('pickupAvailable', False),
            "ship_available_message": inventory_info.get('shipAvailableMessage', ''),
            "add_to_cart_enable": inventory_info.get('addToCartEnable', False),
            
            # Categories
            "category": product_info.get('tier1Category', 'N/A'),
            "sub_category": product_info.get('tier2Category', ''),
            "product_type": product_info.get('productType', ''),
            
            # Reviews
            "rating": reviews_info.get('overallRating', ''),
            "review_count": reviews_info.get('reviewCount', ''),
            "review_message": reviews_info.get('shortMessage', ''),
            
            # Additional Details
            "gtin": prod_details.get('gtin', ''),
            "guarantee_text": product_info.get('guaranteeText', ''),
            "canonical_url": f"https://www.walgreens.com{prod_details.get('canonicalUrl', '')}",
            "is_web_exclusive": prod_details.get('webExclusive', ''),
            "walgreens_brand": product_info.get('walgreensBrand', False),
            
            # Product Details
            "details_type": product_info.get('detailsType', ''),
            "age_restricted": inventory_info.get('ageRestricted', False),
            "age_eligible": prod_details.get('ageEligible', ''),
            "discountable": prod_details.get('discountable', False),
            "on_clearance": prod_details.get('onClearance', False)
        }
        
        return product
        
    except Exception as e:
        print(f"Error extracting product info: {e}")
        return None

def initialize_compare_session():
    """Initialize comparison session if not exists"""
    if 'compare_products' not in session:
        session['compare_products'] = []
        session.modified = True

@app.route('/')
def index():
    """Home page with product suggestions and search"""
    initialize_compare_session()
    suggestions = fetch_product_suggestions()
    return render_template('index.html', suggestions=suggestions)

@app.route('/api/suggestions')
def get_suggestions_api():
    """API endpoint for product suggestions (JSON format)"""
    suggestions = fetch_product_suggestions()
    return jsonify({
        'success': True,
        'suggestions': suggestions,
        'count': len(suggestions)
    })

@app.route('/search', methods=['GET'])
def search_product():
    """Search product by ID"""
    product_id = request.args.get('product_id', '').strip()
    
    if not product_id:
        suggestions = fetch_product_suggestions()
        return render_template('index.html', 
                             suggestions=suggestions, 
                             error="Please enter a product ID")
    
    product = fetch_product(product_id)
    
    if product:
        initialize_compare_session()
        return render_template('product.html', product=product)
    else:
        suggestions = fetch_product_suggestions()
        return render_template('index.html', 
                             suggestions=suggestions, 
                             error="Product not found")

@app.route('/api/product/<product_id>')
def get_product_api(product_id):
    """API endpoint for product details (JSON format)"""
    product = fetch_product(product_id)
    
    if product:
        return jsonify({
            'success': True,
            'product': product
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Product not found'
        }), 404

@app.route('/product/<product_id>')
def product_detail(product_id):
    """Product details page"""
    product = fetch_product(product_id)
    
    if product:
        initialize_compare_session()
        return render_template('product.html', product=product)
    else:
        suggestions = fetch_product_suggestions()
        return render_template('index.html', 
                             suggestions=suggestions, 
                             error="Product not found")

@app.route('/add_to_compare', methods=['POST'])
def add_to_compare():
    """Add product to comparison list"""
    data = request.json
    product_id = data.get('product_id')
    
    if not product_id:
        return jsonify({"success": False, "message": "Product ID is required"})
    
    initialize_compare_session()
    
    # Check if product is already in comparison
    compare_products = session.get('compare_products', [])
    
    if len(compare_products) >= 3:
        return jsonify({"success": False, "message": "Maximum 3 products can be compared"})
    
    if any(p['id'] == product_id for p in compare_products):
        return jsonify({"success": False, "message": "Product already in comparison"})
    
    # Fetch product details
    product = fetch_product(product_id)
    if not product:
        return jsonify({"success": False, "message": "Product not found"})
    
    # Store only essential comparison data
    compare_data = {
        "id": product["id"],
        "name": product["name"],
        "display_name": product["display_name"],
        "image_url": product["image_url"],
        "brand": product["brand"],
        "category": product["category"],
        "sub_category": product["sub_category"],
        "regular_price": product["regular_price"],
        "unit_price": product["unit_price"],
        "unit_price_size": product["unit_price_size"],
        "rating": product["rating"],
        "review_count": product["review_count"],
        "size_count": product["size_count"],
        "ship_available": product["ship_available"],
        "pickup_available": product["pickup_available"],
        "walgreens_brand": product["walgreens_brand"],
        "description": product["description"][:150] + "..." if product["description"] and len(product["description"]) > 150 else (product["description"] or "")
    }
    
    compare_products.append(compare_data)
    session['compare_products'] = compare_products
    session.modified = True
    
    return jsonify({
        "success": True, 
        "message": "Product added to comparison",
        "count": len(compare_products)
    })

@app.route('/remove_from_compare', methods=['POST'])
def remove_from_compare():
    """Remove product from comparison list"""
    data = request.json
    product_id = data.get('product_id')
    
    if not product_id:
        return jsonify({"success": False, "message": "Product ID is required"})
    
    initialize_compare_session()
    compare_products = session.get('compare_products', [])
    
    # Remove product
    compare_products = [p for p in compare_products if p['id'] != product_id]
    
    session['compare_products'] = compare_products
    session.modified = True
    
    return jsonify({
        "success": True, 
        "message": "Product removed from comparison",
        "count": len(compare_products)
    })

@app.route('/api/compare')
def get_compare_api():
    """API endpoint for comparison data (JSON format)"""
    initialize_compare_session()
    compare_products = session.get('compare_products', [])
    
    return jsonify({
        'success': True,
        'products': compare_products,
        'count': len(compare_products)
    })

@app.route('/compare')
def compare_products():
    """Comparison page"""
    initialize_compare_session()
    compare_products = session.get('compare_products', [])
    
    # Get all available attributes from products for table headers
    all_attributes = set()
    for product in compare_products:
        all_attributes.update(product.keys())
    
    # Remove id and image_url from attributes list (we'll handle them separately)
    table_attributes = [attr for attr in all_attributes 
                       if attr not in ['id', 'image_url']]
    
    # Sort attributes for consistent display
    table_attributes.sort()
    
    return render_template('compare.html', 
                         products=compare_products,
                         attributes=table_attributes)

@app.route('/clear_compare')
def clear_compare():
    """Clear all products from comparison"""
    session['compare_products'] = []
    session.modified = True
    return jsonify({"success": True, "message": "Comparison cleared"})

if __name__ == '__main__':
    app.run(debug=True, port=5001)