#include "Items/PickupBase.h"
#include "Characters/EmberCharacter.h"
#include "Components/InventoryComponent.h"
#include "Components/SphereComponent.h"
#include "Items/ItemData.h"

APickupBase::APickupBase()
{
	Trigger = CreateDefaultSubobject<USphereComponent>(TEXT("Trigger"));
	Trigger->InitSphereRadius(60.f);
	Trigger->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	RootComponent = Trigger;
	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(Trigger);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Trigger->OnComponentBeginOverlap.AddDynamic(this, &APickupBase::OnOverlap);
}

APickupBase* APickupBase::SpawnFor(UWorld* World, UItemData* Item, const FVector& Location)
{
	APickupBase* Pickup = World->SpawnActor<APickupBase>(Location, FRotator::ZeroRotator);
	if (Pickup)
	{
		Pickup->Item = Item;
		Pickup->Mesh->SetStaticMesh(Item ? Item->PickupMesh : nullptr);
	}
	return Pickup;
}

void APickupBase::OnOverlap(UPrimitiveComponent* Comp, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex,
							bool bSweep, const FHitResult& Sweep)
{
	AEmberCharacter* Player = Cast<AEmberCharacter>(Other);
	if (Player && Item && Player->GetInventory()->AddItem(Item))
	{
		Destroy();
	}
}
