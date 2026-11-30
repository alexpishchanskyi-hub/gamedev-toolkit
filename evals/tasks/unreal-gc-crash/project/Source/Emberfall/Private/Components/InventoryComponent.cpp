#include "Components/InventoryComponent.h"
#include "Items/ItemData.h"

bool UInventoryComponent::AddItem(UItemData* Item, int32 Count)
{
	if (!Item || Count <= 0 || (!Items.Contains(Item) && Items.Num() >= Capacity))
	{
		return false;
	}
	Items.FindOrAdd(Item) += Count;
	OnInventoryChanged.Broadcast();
	return true;
}

bool UInventoryComponent::RemoveItem(UItemData* Item, int32 Count)
{
	int32* Have = Items.Find(Item);
	if (!Have || *Have < Count)
	{
		return false;
	}
	*Have -= Count;
	if (*Have == 0)
	{
		Items.Remove(Item);
	}
	OnInventoryChanged.Broadcast();
	return true;
}

int32 UInventoryComponent::CountOf(const UItemData* Item) const
{
	const int32* Have = Items.Find(Item);
	return Have ? *Have : 0;
}
