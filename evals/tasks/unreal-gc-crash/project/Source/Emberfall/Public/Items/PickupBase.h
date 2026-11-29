#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PickupBase.generated.h"

class USphereComponent;
class UItemData;

UCLASS()
class EMBERFALL_API APickupBase : public AActor
{
	GENERATED_BODY()

public:
	APickupBase();

	static APickupBase* SpawnFor(UWorld* World, UItemData* Item, const FVector& Location);

protected:
	UFUNCTION()
	void OnOverlap(UPrimitiveComponent* Comp, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex, bool bSweep,
				   const FHitResult& Sweep);

	UPROPERTY(VisibleAnywhere, Category = "Pickup")
	TObjectPtr<USphereComponent> Trigger;

	UPROPERTY(VisibleAnywhere, Category = "Pickup")
	TObjectPtr<UStaticMeshComponent> Mesh;

	UPROPERTY(EditAnywhere, Category = "Pickup")
	TObjectPtr<UItemData> Item;
};
