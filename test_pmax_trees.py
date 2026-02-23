"""Test PMax listing group filter trees — depth & width."""
import sys; sys.stdout.reconfigure(encoding='utf-8')
from bdos import connect
ctx = connect('missisleepy-hu')

client = ctx.client._client
customer_id = ctx.customer_id
campaign_id = '23597637541'
campaign_rn = f'customers/{customer_id}/campaigns/{campaign_id}'
asset_group_id = '6678690060'
asset_group_rn = f'customers/{customer_id}/assetGroups/{asset_group_id}'
google_ads_service = client.get_service('GoogleAdsService')

from google.ads.googleads.v23.services.types.google_ads_service import MutateOperation
from google.ads.googleads.v23.services.types.asset_group_listing_group_filter_service import AssetGroupListingGroupFilterOperation
from google.ads.googleads.v23.resources.types.asset_group_listing_group_filter import (
    AssetGroupListingGroupFilter, ListingGroupFilterDimension
)

temp_counter = [0]

def next_temp():
    temp_counter[0] -= 1
    return temp_counter[0]

def get_current_filters():
    rows = ctx.client.query(f"""
        SELECT asset_group_listing_group_filter.resource_name,
               asset_group_listing_group_filter.type,
               asset_group_listing_group_filter.parent_listing_group_filter,
               asset_group.id
        FROM asset_group_listing_group_filter
        WHERE asset_group.id = {asset_group_id}
    """)
    return rows

def remove_ops(rows):
    """Topological sort — leaves first, then parents, then root."""
    ops = []
    remaining = list(rows)
    while remaining:
        parent_of_remaining = {r.get('parent_listing_group_filter', '') for r in remaining}
        leaves = [r for r in remaining if r['resource_name'] not in parent_of_remaining]
        if not leaves:
            leaves = remaining
        for leaf in leaves:
            op = AssetGroupListingGroupFilterOperation(remove=leaf['resource_name'])
            ops.append(MutateOperation(asset_group_listing_group_filter_operation=op))
            remaining.remove(leaf)
    return ops

def make_root(ops):
    tid = next_temp()
    rn = f'customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~{tid}'
    f = AssetGroupListingGroupFilter()
    f.resource_name = rn
    f.asset_group = asset_group_rn
    f.type_ = 2  # SUBDIVISION
    f.listing_source = 2  # SHOPPING
    ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=f)))
    return rn

def make_unit(ops, parent_rn, included, setup_fn):
    """UNIT_INCLUDED (3) or UNIT_EXCLUDED (4)"""
    f = AssetGroupListingGroupFilter()
    f.asset_group = asset_group_rn
    f.type_ = 3 if included else 4
    f.listing_source = 2
    f.parent_listing_group_filter = parent_rn
    setup_fn(f)
    ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=f)))

def make_subdiv(ops, parent_rn, setup_fn):
    tid = next_temp()
    rn = f'customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~{tid}'
    f = AssetGroupListingGroupFilter()
    f.resource_name = rn
    f.asset_group = asset_group_rn
    f.type_ = 2  # SUBDIVISION
    f.listing_source = 2
    f.parent_listing_group_filter = parent_rn
    setup_fn(f)
    ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=f)))
    return rn

def send(ops, test_name):
    try:
        resp = google_ads_service.mutate(customer_id=customer_id, mutate_operations=ops)
        count = len(resp.mutate_operation_responses)
        print(f'  OK! {count} ops')
        return True
    except Exception as e:
        if hasattr(e, 'failure'):
            for err in e.failure.errors:
                idx_str = ''
                for fp in err.location.field_path_elements:
                    if fp.index:
                        idx_str = f'[{fp.index}]'
                        break
                print(f'  BLAD{idx_str}: {err.message}')
        else:
            print(f'  BLAD: {e}')
        return False

def pt(val, level=2):
    """product_type with value and level (PMax: LEVEL1=2)"""
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_type = ListingGroupFilterDimension.ProductType(value=val, level=level)
        f.case_value = dim
    return fn

def pt_others(level=2):
    """product_type "others" (level set, no value)"""
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_type = ListingGroupFilterDimension.ProductType(level=level)
        f.case_value = dim
    return fn

def brand(val):
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_brand = ListingGroupFilterDimension.ProductBrand(value=val)
        f.case_value = dim
    return fn

def brand_others(f):
    dim = ListingGroupFilterDimension()
    dim.product_brand = ListingGroupFilterDimension.ProductBrand()
    f.case_value = dim

def cl(val, index=2):
    """custom_attribute (PMax: INDEX0=2)"""
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_custom_attribute = ListingGroupFilterDimension.ProductCustomAttribute(value=val, index=index)
        f.case_value = dim
    return fn

def cl_others(index=2):
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_custom_attribute = ListingGroupFilterDimension.ProductCustomAttribute(index=index)
        f.case_value = dim
    return fn

def item_id(val):
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_item_id = ListingGroupFilterDimension.ProductItemId(value=val)
        f.case_value = dim
    return fn

def item_id_others(f):
    dim = ListingGroupFilterDimension()
    dim.product_item_id = ListingGroupFilterDimension.ProductItemId()
    f.case_value = dim

def condition(val):
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_condition = ListingGroupFilterDimension.ProductCondition(condition=val)
        f.case_value = dim
    return fn

def condition_others(f):
    dim = ListingGroupFilterDimension()
    dim.product_condition = ListingGroupFilterDimension.ProductCondition()
    f.case_value = dim

def channel(val):
    def fn(f):
        dim = ListingGroupFilterDimension()
        dim.product_channel = ListingGroupFilterDimension.ProductChannel(channel=val)
        f.case_value = dim
    return fn

def channel_others(f):
    dim = ListingGroupFilterDimension()
    dim.product_channel = ListingGroupFilterDimension.ProductChannel()
    f.case_value = dim


results = {}

# ============================================
# WIDTH TESTS (flat, 1 level)
# ============================================

# TEST A: Wide — 10 product types
print('=== TEST A: Width=10 (10 product types + others) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
for i in range(10):
    make_unit(ops, root_rn, True, pt(f'Typ_{i+1}', 2))
make_unit(ops, root_rn, False, pt_others(2))  # UNIT_EXCLUDED for "others"
results['A: width=10'] = send(ops, 'wide_10')

# TEST B: Wide — 20 brands
print('=== TEST B: Width=20 (20 brands + others) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
for i in range(20):
    make_unit(ops, root_rn, True, brand(f'Brand_{i+1}'))
make_unit(ops, root_rn, False, brand_others)
results['B: width=20'] = send(ops, 'wide_20')

# TEST C: Wide — 50 item IDs
print('=== TEST C: Width=50 (50 item IDs + others) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
for i in range(50):
    make_unit(ops, root_rn, True, item_id(f'SKU-{i+1:04d}'))
make_unit(ops, root_rn, False, item_id_others)
results['C: width=50'] = send(ops, 'wide_50')

# ============================================
# DEPTH TESTS
# ============================================

# TEST D: Depth=2 — Type L1 → L2
print('=== TEST D: Depth=2 (Type L1 -> L2) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
l1_rn = make_subdiv(ops, root_rn, pt('Bielizna', 2))
make_unit(ops, l1_rn, True, pt('Biustonosze', 3))
make_unit(ops, l1_rn, True, pt('Majtki', 3))
make_unit(ops, l1_rn, False, pt_others(3))
make_unit(ops, root_rn, False, pt_others(2))
results['D: depth=2'] = send(ops, 'depth_2')

# TEST E: Depth=3 — Type L1 → L2 → L3
print('=== TEST E: Depth=3 (Type L1 -> L2 -> L3) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
l1_rn = make_subdiv(ops, root_rn, pt('Bielizna', 2))
l2_rn = make_subdiv(ops, l1_rn, pt('Biustonosze', 3))
make_unit(ops, l2_rn, True, pt('Push-up', 4))
make_unit(ops, l2_rn, True, pt('Sportowe', 4))
make_unit(ops, l2_rn, False, pt_others(4))
make_unit(ops, l1_rn, False, pt_others(3))
make_unit(ops, root_rn, False, pt_others(2))
results['E: depth=3'] = send(ops, 'depth_3')

# TEST F: Depth=4 — Type L1 → L2 → L3 → L4
print('=== TEST F: Depth=4 (Type L1 -> L2 -> L3 -> L4) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
l1_rn = make_subdiv(ops, root_rn, pt('Bielizna', 2))
l2_rn = make_subdiv(ops, l1_rn, pt('Biustonosze', 3))
l3_rn = make_subdiv(ops, l2_rn, pt('Push-up', 4))
make_unit(ops, l3_rn, True, pt('Czarne', 5))
make_unit(ops, l3_rn, True, pt('Biale', 5))
make_unit(ops, l3_rn, False, pt_others(5))
make_unit(ops, l2_rn, False, pt_others(4))
make_unit(ops, l1_rn, False, pt_others(3))
make_unit(ops, root_rn, False, pt_others(2))
results['F: depth=4'] = send(ops, 'depth_4')

# TEST G: Depth=5 — Type L1 → L2 → L3 → L4 → L5
print('=== TEST G: Depth=5 (Type L1 -> L2 -> L3 -> L4 -> L5) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
l1_rn = make_subdiv(ops, root_rn, pt('Bielizna', 2))
l2_rn = make_subdiv(ops, l1_rn, pt('Biustonosze', 3))
l3_rn = make_subdiv(ops, l2_rn, pt('Push-up', 4))
l4_rn = make_subdiv(ops, l3_rn, pt('Czarne', 5))
make_unit(ops, l4_rn, True, pt('XS', 6))
make_unit(ops, l4_rn, True, pt('S', 6))
make_unit(ops, l4_rn, True, pt('M', 6))
make_unit(ops, l4_rn, False, pt_others(6))
make_unit(ops, l3_rn, False, pt_others(5))
make_unit(ops, l2_rn, False, pt_others(4))
make_unit(ops, l1_rn, False, pt_others(3))
make_unit(ops, root_rn, False, pt_others(2))
results['G: depth=5'] = send(ops, 'depth_5')

# ============================================
# MIXED DIMENSION DEPTH TESTS
# ============================================

# TEST H: Brand → Type L1 → L2 (3 levels, mixed dimensions)
print('=== TEST H: Brand -> Type L1 -> L2 (mixed, depth=3) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
triumph_rn = make_subdiv(ops, root_rn, brand('Triumph'))
t_l1_rn = make_subdiv(ops, triumph_rn, pt('Bielizna', 2))
make_unit(ops, t_l1_rn, True, pt('Biustonosze', 3))
make_unit(ops, t_l1_rn, False, pt_others(3))
make_unit(ops, triumph_rn, False, pt_others(2))
make_unit(ops, root_rn, False, brand_others)
results['H: brand>L1>L2'] = send(ops, 'mixed_depth_3')

# TEST I: CL0 → Brand → Type L1 (3 mixed dimensions)
print('=== TEST I: CL0 -> Brand -> Type L1 (3 different dims) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
bs_rn = make_subdiv(ops, root_rn, cl('bestseller', 2))
triumph_rn = make_subdiv(ops, bs_rn, brand('Triumph'))
make_unit(ops, triumph_rn, True, pt('Bielizna', 2))
make_unit(ops, triumph_rn, False, pt_others(2))
make_unit(ops, bs_rn, False, brand_others)
make_unit(ops, root_rn, False, cl_others(2))
results['I: CL0>brand>L1'] = send(ops, 'three_dims')

# ============================================
# WIDTH + DEPTH COMBO
# ============================================

# TEST J: Wide root (5 brands) each with 3 product types
print('=== TEST J: 5 brands x 3 types each (wide + deep) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
for i in range(5):
    brand_rn = make_subdiv(ops, root_rn, brand(f'Brand_{i+1}'))
    for j in range(3):
        make_unit(ops, brand_rn, True, pt(f'Type_{j+1}', 2))
    make_unit(ops, brand_rn, False, pt_others(2))
make_unit(ops, root_rn, False, brand_others)
results['J: 5x3 (wide+deep)'] = send(ops, 'wide_deep')

# TEST K: UNIT_EXCLUDED test (some included, some excluded)
print('=== TEST K: Mix INCLUDED + EXCLUDED (selective) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn = make_root(ops)
make_unit(ops, root_rn, True, brand('Triumph'))    # included
make_unit(ops, root_rn, True, brand('Sloggi'))     # included
make_unit(ops, root_rn, False, brand('Cheap'))     # EXCLUDED
make_unit(ops, root_rn, False, brand_others)       # excluded others
results['K: incl+excl mix'] = send(ops, 'incl_excl')

# ============================================
# RESTORE
# ============================================
print('\n=== RESTORE: All Products (simple) ===')
temp_counter[0] = 0
current = get_current_filters()
ops = remove_ops(current)
root_rn2 = f'customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~-1'
root_f = AssetGroupListingGroupFilter()
root_f.resource_name = root_rn2
root_f.asset_group = asset_group_rn
root_f.type_ = 2
root_f.listing_source = 2
ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=root_f)))
ee_rn = f'customers/{customer_id}/assetGroupListingGroupFilters/{asset_group_id}~-2'
ee_dim = ListingGroupFilterDimension()
ee_dim.product_item_id = ListingGroupFilterDimension.ProductItemId()
ee_f = AssetGroupListingGroupFilter()
ee_f.resource_name = ee_rn
ee_f.asset_group = asset_group_rn
ee_f.type_ = 3  # UNIT_INCLUDED
ee_f.listing_source = 2
ee_f.parent_listing_group_filter = root_rn2
ee_f.case_value = ee_dim
ops.append(MutateOperation(asset_group_listing_group_filter_operation=AssetGroupListingGroupFilterOperation(create=ee_f)))
send(ops, 'restore')

# RESULTS
print()
print('=' * 60)
print('WYNIKI:')
for name, ok in results.items():
    print(f'  {name:25} {"OK" if ok else "FAIL"}')
print(f'\n  {sum(results.values())}/{len(results)} passed')
