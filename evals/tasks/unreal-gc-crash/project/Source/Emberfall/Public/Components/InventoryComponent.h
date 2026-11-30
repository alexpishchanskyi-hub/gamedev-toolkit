#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "InventoryComponent.generated.h"

class UItemData;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnInventoryChanged);

UCLASS(ClassGroup = (Ember), meta = (BlueprintSpawnableComponent))
class EMBERFALL_API UInventoryComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	bool AddItem(UItemData* Item, int32 Count = 1);
	bool RemoveItem(UItemData* Item, int32 Count = 1);
	int32 CountOf(const UItemData* Item) const;

	UPROPERTY(BlueprintAssignable, Category = "Inventory")
	FOnInventoryChanged OnInventoryChanged;

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Inventory")
	int32 Capacity = 24;

	UPROPERTY(VisibleInstanceOnly, Category = "Inventory")
	TMap<TObjectPtr<UItemData>, int32> Items;
};
